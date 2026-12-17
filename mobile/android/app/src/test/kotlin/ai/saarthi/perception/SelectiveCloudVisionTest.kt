package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.perception.PerceptionFixtures.obs
import ai.saarthi.perception.PolicyFixtures.button
import ai.saarthi.perception.PolicyFixtures.field
import ai.saarthi.perception.PolicyFixtures.n
import ai.saarthi.perception.PolicyFixtures.row
import ai.saarthi.perception.SyntheticFrames.box
import ai.saarthi.perception.privacy.ProvenanceJson
import ai.saarthi.perception.privacy.RedactionEngineIdentity
import ai.saarthi.perception.privacy.RedactionEngineRegistry
import ai.saarthi.perception.privacy.ScreenRiskClassifier
import ai.saarthi.perception.privacy.ScreenRiskClassifier.Decision
import ai.saarthi.perception.privacy.ScreenRiskClassifier.Reason
import ai.saarthi.screen.ScreenNormalizer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.security.MessageDigest
import java.util.Base64

/**
 * Selective Cloud Vision — the required 16-case matrix plus contract checks. SYNTHETIC screens only;
 * MockOcrEngine stands in for the on-device engine; no network, no device.
 */
class SelectiveCloudVisionTest {
    private val o = obs(w = 540, h = 1200)
    private val bank = obs(pkg = "com.snapwork.hdfc", w = 540, h = 1200)
    private val financial = setOf("com.snapwork.hdfc")
    private val same = { CloudVisionGate.LiveScreen.SAME_SCREEN }

    private fun at(i: Int) = box(20, 100 + i * 60, 400, 140 + i * 60)
    private fun ocr(vararg texts: String, obsId: ObservationId = o) =
        OcrResult.Success(texts.mapIndexed { i, t -> OcrLine(t, at(i), 0.95f, observationId = obsId) }, "mock-ocr", obsId)

    private fun classify(
        nodes: List<ScreenNormalizer.RawNode>,
        ocr: OcrResult? = OcrResult.Success(emptyList(), "mock-ocr", o),
        verified: Boolean = true,
        observation: ObservationId = o,
        secure: Boolean = false,
    ) = ScreenRiskClassifier.classify(ScreenRiskClassifier.Evidence(observation, nodes, ocr, verified, secure, financial, setOf("upi", "aadhaar")))

    private fun assertAllowed(r: ScreenRiskClassifier.Result) {
        assertTrue("expected uploadable, got ${r.decision} ${r.reasons}", r.decision.uploadable)
        assertTrue(r.reasons.none { it in ScreenRiskClassifier.BLOCKING })
        assertNotNull(r.plan)
    }

    private fun assertBlocked(r: ScreenRiskClassifier.Result, reason: Reason) {
        assertEquals(Decision.BLOCK_CLOUD, r.decision)
        assertTrue("expected $reason in ${r.reasons}", reason in r.reasons)
        assertNull("a blocked screen has no redaction plan", r.plan)
    }

    // ---- screens ----------------------------------------------------------------------------------------

    private val settings = listOf(
        n(text = "Settings"),
        button("Search settings"),
        row("Network & internet"), row("Wi-Fi, mobile data"), row("Connected devices"),
        row("Passwords, passkeys & accounts"), row("Sign in to your Google account"),
    )
    private val settingsOcr get() = ocr("Settings", "Network & internet", "Wi-Fi, mobile data", "Passwords, passkeys & accounts")

    private val password = listOf(
        n(text = "Sign in"),
        field("Email", viewId = "com.example:id/email"),
        n(role = "edit_text", editable = true, password = true, b = listOf(0.1, 0.4, 0.9, 0.46)),
        button("Next"),
    )

    // 1
    @Test fun androidSettingsIsAllowed() {
        val r = classify(settings, settingsOcr)
        assertAllowed(r)
        assertEquals(Decision.ALLOW_CLOUD, r.decision)
        assertEquals(0, r.plan!!.privateValueLines)
        assertTrue("control labels stay readable", r.plan!!.keptLabelLines >= 3)
    }

    // 2
    @Test fun wifiScreenIsAllowed() {
        val nodes = listOf(
            n(text = "Wi-Fi", role = "switch", clickable = true), row("Use Wi-Fi"), row("HomeNet_5G"), row("Connected"),
            row("Add network"), button("Saved networks"),
        )
        val r = classify(nodes, ocr("Use Wi-Fi", "HomeNet_5G", "Connected", "Add network"))
        assertAllowed(r)
        assertEquals(Decision.ALLOW_CLOUD, r.decision)
        assertEquals(4, r.plan!!.keptLabelLines)
    }

    // 3
    @Test fun browserNavigationIsAllowedEvenWithSignInLinkBesideUrlBar() {
        val nodes = listOf(
            field("news.example.com", viewId = "com.android.chrome:id/url_bar"),
            n(text = "Sign in", role = "link", clickable = true),
            n(text = "Top stories", role = "link", clickable = true),
            n(text = "Markets rally as investors weigh the latest policy decision from the central bank"),
        )
        val r = classify(nodes, ocr("news.example.com", "Sign in", "Top stories", "Markets rally as investors weigh"))
        assertAllowed(r)
        assertEquals(1, r.plan!!.protectedDisplayPx.size) // the URL bar's typed content is filled
        assertTrue(r.plan!!.contentLines >= 1) // page body text is filled
    }

    // 4
    @Test fun socialAndMessagingNavigationAreAllowed() {
        val social = listOf(
            n(text = "Home", role = "tab", clickable = true), n(text = "Reels", role = "tab", clickable = true),
            n(text = "Profile", role = "tab", clickable = true), n(desc = "Like", role = "image_button", clickable = true),
            n(text = "Had a great day at the beach with friends and family"),
        )
        val s = classify(social, ocr("Home", "Reels", "Profile", "Had a great day at the beach"))
        assertAllowed(s)
        assertEquals(1, s.plan!!.contentLines)

        val chat = listOf(
            n(text = "See you at the station", chat = true),
            n(text = "Pinned message", role = "button", clickable = true),
            field("Type a message", viewId = "com.whatsapp:id/entry"),
            n(desc = "Send", role = "image_button", clickable = true),
        )
        assertAllowed(classify(chat, ocr("See you at the station", "Pinned message", "Type a message")))
    }

    // 5
    @Test fun shoppingNavigationIsAllowedWithPricesRedacted() {
        val nodes = listOf(
            field("Search Amazon.in", viewId = "in.amazon.mShop.android.shopping:id/rs_search_src_text"),
            n(text = "Wireless earbuds with mic"), button("Add to Cart"), button("Buy Now"),
        )
        val r = classify(nodes, ocr("Wireless earbuds with mic", "₹1,499", "Add to Cart", "Buy Now"))
        assertAllowed(r)
        assertEquals(Decision.ALLOW_AFTER_REDACTION, r.decision)
        assertEquals(1, r.plan!!.privateValueLines)
    }

    private val bankDashboard = listOf(
        button("Accounts"), button("Transfer"), button("Cards"), n(text = "Savings Account"), row("View statement"),
    )
    private val bankOcr get() = ocr("Accounts", "Savings A/c XXXX1234", "Balance ₹12,345.00", "View statement", obsId = bank)

    // 6
    @Test fun bankingDashboardIsAllowedAfterRedactionNotBlockedByPackage() {
        val r = classify(bankDashboard, bankOcr, observation = bank)
        assertAllowed(r)
        assertEquals(Decision.ALLOW_AFTER_REDACTION, r.decision)
        assertEquals(2, r.plan!!.privateValueLines)
        assertTrue(Reason.PRIVATE_VALUES_REDACTED in r.reasons)
    }

    @Test fun bankingDashboardRedactionIsAppliedToRealPixels() {
        val s = BankScene()
        val r = ScreenshotRedactor.redact(s.frame, MockOcrEngine(verified = true), s.ocr, s.fused.candidates, plan = s.policy.plan)
        r as ScreenshotRedactor.Result.Redacted
        assertEquals(ScreenshotRedactor.MODE_PRIVATE_VALUES, r.attestation.mode)
        assertEquals(2, r.attestation.regions.size)
        val regions = r.attestation.regions.map { intArrayOf(it.left.toInt(), it.top.toInt(), it.right.toInt(), it.bottom.toInt()) }
        assertTrue(ScreenshotRedactor.allFilled(r.argb, r.width, regions))
        // The "Accounts" control label is NOT filled: grounding still sees it.
        val crop = r.cropDisplayPx!!
        val lx = (60 - crop.left).toInt()
        val ly = (230 - crop.top).toInt()
        assertTrue(r.argb[ly * r.width + lx] != OcrRedactionCoverage.SOLID_MASK_ARGB)
    }

    // 7
    @Test fun passwordEntryIsBlockedEvenWhenOcrFailed() {
        assertBlocked(classify(password, settingsOcr), Reason.PASSWORD_FIELD)
        assertBlocked(classify(password, ocr = null), Reason.PASSWORD_FIELD)
    }

    // 8
    @Test fun otpEntryIsBlockedInAnyLanguage() {
        val boxes = (0 until 6).map { i -> n(role = "edit_text", editable = true, b = listOf(0.05 + i * 0.15, 0.4, 0.15 + i * 0.15, 0.46)) }
        assertBlocked(classify(listOf(n(text = "Enter OTP sent to your phone")) + boxes), Reason.OTP_ENTRY)
        assertBlocked(classify(boxes), Reason.OTP_ENTRY) // digit boxes alone, no words
        assertBlocked(classify(listOf(field("ओटीपी दर्ज करें"), button("जारी रखें"))), Reason.OTP_ENTRY)
    }

    @Test fun otpMentionedInAnSmsIsRedactedNotBlocked() {
        val sms = listOf(n(text = "123456 is your OTP for login. Do not share it with anyone.", chat = true))
        val r = classify(sms, ocr("123456 is your OTP for login"))
        assertAllowed(r)
        assertEquals(1, r.plan!!.privateValueLines)
    }

    // 9
    @Test fun pinEntryIsBlocked() {
        val keypad = (0..9).map { d -> n(text = "$d", role = "button", clickable = true) }
        assertBlocked(classify(listOf(n(text = "Enter UPI PIN")) + keypad), Reason.PIN_ENTRY)
        assertBlocked(classify(listOf(field("Enter 4-digit MPIN"))), Reason.PIN_ENTRY)
        // "Pin chat" and "PIN code" are not credentials.
        assertAllowed(classify(listOf(button("Pin chat"), field("PIN code", viewId = "x:id/postal")), ocr("Pin chat")))
    }

    // 10
    @Test fun paymentAuthorisationIsBlocked() {
        assertBlocked(classify(listOf(n(text = "Order summary"), button("Pay ₹499"))), Reason.PAYMENT_AUTHORISATION)
        assertBlocked(classify(listOf(button("Confirm payment"))), Reason.PAYMENT_AUTHORISATION)
        assertBlocked(classify(listOf(field("CVV"), button("Continue"))), Reason.CARD_SECURITY_ENTRY)
    }

    // 11
    @Test fun authenticationScreenIsBlocked() {
        val login = listOf(n(text = "Sign in"), field("Email or phone", viewId = "com.google:id/identifierId"), button("Next"))
        assertBlocked(classify(login), Reason.AUTH_ENTRY)
        assertBlocked(classify(listOf(n(text = "Customer ID"), field(null, viewId = "bank:id/cust_id"), button("Login"))), Reason.AUTH_ENTRY)
    }

    // 12
    @Test fun ocrFailureKeepsTheScreenLocal() {
        fun reasonOf(r: ScreenRiskClassifier.Result): Reason {
            assertEquals(Decision.LOCAL_ONLY_UNCERTAIN, r.decision)
            return r.reasons.single()
        }
        assertEquals(Reason.OCR_FAILED, reasonOf(classify(settings, OcrResult.Failure(OcrFailure.TIMEOUT, "mock-ocr"))))
        assertEquals(Reason.OCR_UNAVAILABLE, reasonOf(classify(settings, ocr = null)))
        assertEquals(Reason.OCR_UNAVAILABLE, reasonOf(classify(settings, settingsOcr, verified = false)))
        assertEquals(Reason.OCR_STALE, reasonOf(classify(settings, ocr("Settings", obsId = o.copy(frameSeq = 9)))))
        val gate = inputs(classify(settings, ocr = null))
        assertEquals(CloudVisionGate.Decision.Denied(CloudVisionGate.DenyReason.SCREEN_UNCERTAIN), CloudVisionGate.preCheck(gate))
    }

    // 13
    @Test fun redactionFailureBlocksTheScreenshot() {
        val s = BankScene()
        val stale = s.policy.plan!!.copy(observation = bank.copy(frameSeq = 99))
        assertEquals(
            ScreenshotRedactor.BlockReason.PLAN_STALE,
            (ScreenshotRedactor.redact(s.frame, MockOcrEngine(verified = true), s.ocr, s.fused.candidates, plan = stale) as ScreenshotRedactor.Result.Blocked).reason,
        )
        val anonymous = object : OcrEngine {
            override val id = "anon"
            override val verifiedForRedaction = true
            override fun supports(script: OcrScript) = true
            override fun recognize(frame: PixelFrame, scripts: Set<OcrScript>) = s.ocr
        }
        assertEquals(
            ScreenshotRedactor.BlockReason.NO_ENGINE_IDENTITY,
            (ScreenshotRedactor.redact(s.frame, anonymous, s.ocr, s.fused.candidates, plan = s.policy.plan) as ScreenshotRedactor.Result.Blocked).reason,
        )
        // Redaction done in the wrong mode for the screen's policy: never sent.
        val allText = ScreenshotRedactor.redact(s.frame, MockOcrEngine(verified = true), s.ocr, s.fused.candidates)
        assertEquals(
            CloudVisionGate.Decision.Denied(CloudVisionGate.DenyReason.REDACTION_MISMATCH),
            CloudVisionGate.finalCheck(inputs(s.policy), allText, { true }, same),
        )
        // A single unfilled pixel fails the read-back.
        val px = IntArray(4) { OcrRedactionCoverage.SOLID_MASK_ARGB }.also { it[3] = 0xFF101010.toInt() }
        assertFalse(ScreenshotRedactor.allFilled(px, 2, listOf(intArrayOf(0, 0, 2, 2))))
        // End to end: a blocked redaction means no upload.
        val t = CountingTransport()
        assertNull(s.selector(t, engine = MockOcrEngine(verified = false)).select(spec, notFound, bank))
        assertEquals(0, t.calls)
    }

    // 14
    @Test fun geminiTimeoutFallsBackToGroqSelection() {
        val s = BankScene()
        var fallbackCalls = 0
        val fallback = PerceptionCoordinator.CloudSelectionStage { _, _, _ -> fallbackCalls++; null }
        val timeout = CountingTransport { p -> VisionGroundReply("analysis_failed", "timeout", p.observationId, null, null, null, false, false) }
        s.selector(timeout, fallback = fallback).select(spec, notFound, bank)
        assertEquals(1, timeout.calls)
        assertEquals(1, fallbackCalls)
        val down = CountingTransport { null }
        s.selector(down, fallback = fallback).select(spec, notFound, bank)
        assertEquals(2, fallbackCalls)
    }

    // 15
    @Test fun sensitiveScreenReachedAfterANormalScreenIsBlockedImmediately() {
        assertAllowed(classify(settings, settingsOcr))
        assertBlocked(classify(password, settingsOcr), Reason.PASSWORD_FIELD)
        assertTrue(ScreenRiskClassifier.liveBlockingReasons(password).isNotEmpty())
        assertTrue(ScreenRiskClassifier.liveBlockingReasons(settings).isEmpty())
        // Captured on an ordinary screen, but the live screen is now a login form: the screenshot is dropped.
        val s = BankScene()
        for ((live, why) in listOf(
            CloudVisionGate.LiveScreen.SENSITIVE to "gate_screen_blocked",
            CloudVisionGate.LiveScreen.CHANGED to "gate_screen_changed",
            CloudVisionGate.LiveScreen.UNKNOWN to "gate_screen_changed",
        )) {
            val t = CountingTransport()
            val out = mutableListOf<String>()
            assertNull(s.selector(t, live = { live }, outcomes = out).select(spec, notFound, bank))
            assertEquals(0, t.calls)
            assertTrue("$why not in $out", why in out)
        }
    }

    // 16
    @Test fun leavingASensitiveScreenReEvaluatesAndAllowsAgain() {
        assertBlocked(classify(password, settingsOcr), Reason.PASSWORD_FIELD)
        assertAllowed(classify(settings, settingsOcr)) // no sticky state
        val s = BankScene()
        val t = CountingTransport()
        s.selector(t).select(spec, notFound, bank)
        assertEquals(1, t.calls)
        val sent = t.last!!
        assertEquals(Decision.ALLOW_AFTER_REDACTION, sent.screenPolicy!!.decision)
        assertEquals(ScreenshotRedactor.MODE_PRIVATE_VALUES, sent.crop.attestation.mode)
    }

    // ---- app-level restrictions never decide alone ------------------------------------------------------

    @Test fun financialPackageMakesOnlyUnlabelledInputsUncertain() {
        val unlabelled = bankDashboard + field(null, viewId = "bank:id/et1")
        val inBank = classify(unlabelled, bankOcr, observation = bank)
        assertEquals(Decision.LOCAL_ONLY_UNCERTAIN, inBank.decision)
        assertEquals(listOf(Reason.UNCLASSIFIED_INPUT_IN_FINANCIAL_APP), inBank.reasons)
        assertAllowed(classify(unlabelled, ocr("Accounts"))) // same screen shape, ordinary app
        assertAllowed(classify(bankDashboard, bankOcr, observation = bank)) // banking app, ordinary screen
    }

    @Test fun configuredKeywordOnAnInputBlocks() {
        assertBlocked(classify(listOf(field("Enter UPI ID"), button("Verify"))), Reason.SENSITIVE_INPUT)
    }

    @Test fun secureWindowAndUnclassifiedScreensNeverUpload() {
        assertBlocked(classify(settings, settingsOcr, secure = true), Reason.SECURE_WINDOW)
        val none = inputs(null)
        assertEquals(CloudVisionGate.Decision.Denied(CloudVisionGate.DenyReason.SCREEN_UNCLASSIFIED), CloudVisionGate.preCheck(none))
        val blocked = inputs(classify(password))
        assertEquals(CloudVisionGate.Decision.Denied(CloudVisionGate.DenyReason.SCREEN_BLOCKED), CloudVisionGate.preCheck(blocked))
    }

    // ---- provenance contract ----------------------------------------------------------------------------

    @Test fun requestCarriesBoundProvenanceAndScreenPolicy() {
        val s = BankScene()
        val t = CountingTransport()
        s.selector(t).select(spec, notFound, bank)
        val p = t.last!!
        val jpeg = byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 1, 2, 3)
        val b64 = Base64.getEncoder().encodeToString(jpeg)
        val json = VisionGroundProtocol.requestJson(p, b64)
        val red = json.getJSONObject("redaction")
        assertEquals("mock-ocr", red.getString("engine_id"))
        assertEquals("test", red.getString("engine_version"))
        assertEquals("0".repeat(64), red.getString("model_sha256"))
        assertEquals("2", red.getString("redactor_version"))
        assertEquals("private_values", red.getString("mode"))
        assertEquals(2, red.getJSONArray("regions").length())
        assertEquals(p.observationId, red.getString("observation_id"))
        val sha = MessageDigest.getInstance("SHA-256").digest(jpeg).joinToString("") { "%02x".format(it) }
        assertEquals(sha, red.getString("image_sha256"))
        val pol = json.getJSONObject("screen_policy")
        assertEquals("ALLOW_AFTER_REDACTION", pol.getString("decision"))
        assertEquals(ScreenRiskClassifier.POLICY_VERSION, pol.getString("policy_version"))
        assertEquals(2, pol.getInt("private_value_lines"))
        assertEquals(sha, ProvenanceJson.sha256OfBase64(b64))
    }

    @Test fun engineRegistryAcceptsOnlyTheExactToken() {
        val id = RedactionEngineIdentity("ppocrv5-ncnn-mobile", "5.0.0", "a".repeat(64))
        val accepted = RedactionEngineRegistry.parseAccepted(" ${id.token} , junk, x@y#short ")
        assertEquals(setOf(id), accepted)
        assertTrue(RedactionEngineRegistry.isAccepted(id, accepted))
        assertFalse(RedactionEngineRegistry.isAccepted(id.copy(modelSha256 = "b".repeat(64)), accepted))
        assertFalse(RedactionEngineRegistry.isAccepted(id.copy(engineVersion = "5.0.1"), accepted))
        assertFalse(RedactionEngineRegistry.isAccepted(null, accepted))
        assertTrue(RedactionEngineRegistry.parseAccepted("").isEmpty()) // production default
    }

    // ---- fixtures -----------------------------------------------------------------------------------------

    private val spec = TargetSpecDto(labels = listOf("Accounts"))
    private val notFound = PerceptionResolution(PerceptionResolution.Status.NOT_FOUND, null, level = PerceptionResolution.Level.LOCAL_VISUAL)

    private fun inputs(policy: ScreenRiskClassifier.Result?) =
        CloudVisionGate.Inputs(true, "2026-12-13", true, 34, false, false, true, 0, screenPolicy = policy)

    private class CountingTransport(
        private val reply: (VisionGroundPayload) -> VisionGroundReply? = { p ->
            VisionGroundReply("target_not_found", "target_not_found", p.observationId, null, null, null, false, false)
        },
    ) : VisionGroundTransport {
        var calls = 0
        var last: VisionGroundPayload? = null
        override fun ground(payload: VisionGroundPayload): VisionGroundReply? {
            calls++
            last = payload
            return reply(payload)
        }
    }

    /** A banking dashboard frame: a labelled button, two private-value lines and an icon. */
    private inner class BankScene {
        val frame = SyntheticFrames.Canvas(540, 1200)
            .rect(40, 200, 240, 260, SyntheticFrames.GREY).rect(60, 220, 120, 240) // "Accounts"
            .rect(60, 320, 200, 340) // "Balance ₹12,345.00"
            .rect(60, 420, 200, 440) // "Savings A/c XXXX1234"
            .rect(420, 500, 480, 560) // icon
            .frame(bank)
        val ocr = OcrResult.Success(
            listOf(
                OcrLine("Accounts", box(50, 210, 130, 250), 0.95f, observationId = bank),
                OcrLine("Balance ₹12,345.00", box(50, 310, 210, 350), 0.95f, observationId = bank),
                OcrLine("Savings A/c XXXX1234", box(50, 410, 210, 450), 0.95f, observationId = bank),
            ),
            "mock-ocr",
            bank,
        )
        val fused: EvidenceFuser.Fused = EvidenceFuser.fuse(
            bank,
            emptyList(),
            emptyList(),
            listOf(
                VisualRegion(box(40, 200, 240, 260), VisualRegion.Kind.BUTTON, 0.4f),
                VisualRegion(box(420, 500, 480, 560), VisualRegion.Kind.ICON, 0.45f),
            ),
        )
        val policy = ScreenRiskClassifier.classify(
            ScreenRiskClassifier.Evidence(bank, listOf(button("Accounts"), button("Transfer")), ocr, true, financialPackages = financial),
        )

        fun selector(
            t: VisionGroundTransport,
            engine: OcrEngine = MockOcrEngine(verified = true),
            live: () -> CloudVisionGate.LiveScreen = same,
            fallback: PerceptionCoordinator.CloudSelectionStage? = null,
            outcomes: MutableList<String> = mutableListOf(),
        ) = CloudGroundingSelector(
            fused = fused, frame = frame, ocrEngine = engine, ocrResult = ocr, protectedBoxesPx = emptyList(),
            gateInputs = { inputs(policy) }, consentStillGranted = { true }, liveScreen = live, transport = t,
            context = CloudGroundingSelector.TaskContext("t1", "check my balance", "en", bank.packageName),
            fallback = fallback, onOutcome = { outcomes += it },
        )
    }
}
