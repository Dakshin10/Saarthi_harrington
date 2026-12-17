package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.overlay.CardPlacement
import ai.saarthi.overlay.TargetGeometryValidator
import ai.saarthi.perception.PerceptionFixtures.el
import ai.saarthi.perception.PerceptionFixtures.obs
import ai.saarthi.perception.PerceptionFixtures.snap
import ai.saarthi.perception.SyntheticFrames.box
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Gemini grounding on the phone: coordinates, fusion policy, protocol, and the mocked end-to-end path. SYNTHETIC. */
class GroundingTest {
    private companion object {
        val SENT_SHA = "ab".repeat(32)
    }

    private val o = obs(w = 540, h = 1200)
    private val now = 1_500L
    private fun nb(y0: Int, x0: Int, y1: Int, x1: Int) = GroundingFusion.NormalizedBox(y0, x0, y1, x1)
    private fun near(a: CardPlacement.RectF, b: CardPlacement.RectF, eps: Float = 0.6f) =
        listOf(a.left - b.left, a.top - b.top, a.right - b.right, a.bottom - b.bottom).all { kotlin.math.abs(it) <= eps }

    // ---- coordinates ------------------------------------------------------------------------------

    @Test
    fun normalizedBoxMapsToImageThenThroughCropToDisplay() {
        val img = GroundingFusion.normalizedToImage(nb(100, 200, 300, 400), 360, 768)!!
        assertTrue(near(img, box(72, 76.8f, 144, 230.4f), 0.01f))
        // Crop 360x768 display px starting at (100, 200), uploaded 1:1.
        val d1 = GroundingFusion.imageToDisplay(img, 360, 768, box(100, 200, 460, 968))!!
        assertTrue(near(d1, box(172, 276.8f, 244, 430.4f), 0.01f))
        // Same crop region uploaded downscaled to 120x256 (3x): same display box.
        val small = GroundingFusion.normalizedToImage(nb(100, 200, 300, 400), 120, 256)!!
        val d3 = GroundingFusion.imageToDisplay(small, 120, 256, box(100, 200, 460, 968))!!
        assertTrue(near(d1, d3, 0.01f))
    }

    @Test
    fun invalidBoxesNeverMap() {
        assertNull(GroundingFusion.normalizedToImage(nb(300, 0, 100, 50), 100, 100)) // misordered
        assertNull(GroundingFusion.normalizedToImage(nb(0, 0, 0, 0), 100, 100)) // empty
        assertNull(GroundingFusion.normalizedToImage(nb(0, 0, 1001, 50), 100, 100)) // out of range
        assertNull(GroundingFusion.normalizedToImage(nb(0, 0, 10, 10), 0, 100))
        assertNull(GroundingFusion.imageToDisplay(box(0, 0, 1, 1), 10, 10, box(5, 5, 5, 5)))
    }

    @Test
    fun offScreenProposalIsRejected() {
        val d = GroundingFusion.decide(GroundingFusion.ModelTarget(nb(0, 0, 10, 10), 0.95f, null), box(600, 1300, 700, 1400), emptyList(), o)
        assertEquals("off_screen", d.rule)
    }

    // ---- fusion policy ------------------------------------------------------------------------------

    private val settingsRow = el("e1", text = "Settings", bounds = listOf(0.05f, 0.40f, 0.95f, 0.45f)) // 27..513 x 480..540
    private fun a11y(vararg e: ai.saarthi.screen.RedactedElement) = AccessibilityCandidates.fromSnapshot(snap(*e), o)
    private fun target(conf: Float = 0.9f, id: String? = null) = GroundingFusion.ModelTarget(nb(0, 0, 1, 1), conf, id)

    @Test
    fun agreeingBoxSnapsToDeviceGeometry() {
        val c = a11y(settingsRow)
        val d = GroundingFusion.decide(target(), box(30, 482, 510, 538), c, o) as GroundingFusion.Decision.Accepted
        assertEquals("box_matches_device", d.rule)
        assertEquals(c.single().boundsPx, d.candidate.boundsPx)
        assertTrue(EvidenceSource.CLOUD_VISION in d.candidate.sources)
        assertFalse(d.candidate.isModelOnlyGeometry)
    }

    @Test
    fun namedCandidateMustAgreeWithTheBox() {
        val c = a11y(settingsRow, el("e2", text = "Help", bounds = listOf(0.05f, 0.60f, 0.95f, 0.65f)))
        val ok = GroundingFusion.decide(target(id = c[0].id), box(40, 485, 500, 535), c, o)
        assertEquals("id_and_box_agree", ok.rule)
        // The id says Settings, the box says Help: conflicting evidence → nobody wins.
        val conflict = GroundingFusion.decide(target(id = c[0].id), box(30, 722, 510, 778), c, o)
        assertEquals("provider_conflict", conflict.rule)
    }

    @Test
    fun iconInsideClickableRowResolvesToTheRow() {
        val c = a11y(settingsRow)
        val d = GroundingFusion.decide(target(), box(40, 490, 80, 530), c, o)
        assertEquals("clickable_host", d.rule)
        assertEquals(c.single().boundsPx, (d as GroundingFusion.Decision.Accepted).candidate.boundsPx)
    }

    @Test
    fun partialOverlapIsUnclear() {
        val c = a11y(el("e1", text = "Gear", clickable = false, bounds = listOf(0.80f, 0.05f, 0.95f, 0.10f))) // 432..513 x 60..120
        val d = GroundingFusion.decide(target(), box(470, 40, 540, 110), c, o)
        assertEquals("unclear_overlap", d.rule)
    }

    @Test
    fun unlabelledIconWithNoDeviceEvidenceIsModelOnlyAndStrict() {
        val icon = box(470, 40, 520, 90)
        val d = GroundingFusion.decide(target(0.9f), icon, emptyList(), o) as GroundingFusion.Decision.Accepted
        assertEquals("model_only", d.rule)
        assertTrue(d.candidate.isModelOnlyGeometry && d.candidate.isHighlightable)
        assertEquals(icon, d.candidate.boundsPx)
        assertNull(d.candidate.label)
        assertEquals("model_only_low_confidence", GroundingFusion.decide(target(0.7f), icon, emptyList(), o).rule)
        assertEquals("model_only_too_large", GroundingFusion.decide(target(0.95f), box(0, 0, 540, 600), emptyList(), o).rule)
    }

    @Test
    fun ocrTextInsideAModelBoxIsKeptAsProvenance() {
        val fused = EvidenceFuser.fuse(o, emptyList(), listOf(OcrLine("Captions", box(120, 300, 220, 330), 0.9f)), emptyList())
        val d = GroundingFusion.decide(target(0.9f), box(100, 290, 300, 340), fused.candidates, o) as GroundingFusion.Decision.Accepted
        assertEquals("model_only_with_ocr", d.rule)
        assertTrue(EvidenceSource.LOCAL_OCR in d.candidate.sources)
    }

    @Test
    fun staleObservationDropsDeviceCandidates() {
        val c = a11y(settingsRow)
        val other = o.copy(scrollKey = "moved")
        val d = GroundingFusion.decide(target(0.9f), box(30, 482, 510, 538), c, other)
        // Device evidence from another observation is ignored; the proposal stands alone for `other`.
        assertEquals("model_only", d.rule)
    }

    // ---- policy and geometry gate ------------------------------------------------------------------

    private fun modelOnly(conf: Float, b: CardPlacement.RectF = box(470, 40, 520, 90)) = PerceptionCandidate(
        id = "c1-g0", label = null, sources = setOf(EvidenceSource.CLOUD_GROUNDING), boundsPx = b, localConfidence = 0f,
        modelSelectionConfidence = conf, interactivity = Interactivity.VISUAL_CONTROL, observation = o,
        provenance = listOf(Evidence(EvidenceSource.CLOUD_GROUNDING, conf, boxPx = b)),
    )

    private fun cloudRes(c: PerceptionCandidate) =
        PerceptionResolution(PerceptionResolution.Status.RESOLVED, c, level = PerceptionResolution.Level.CLOUD_VISION)

    @Test
    fun modelOnlyGeometryNeedsTheHigherBar() {
        assertTrue(GuidanceVisualPolicy.accept(cloudRes(modelOnly(0.85f))) is GuidanceVisualPolicy.Decision.Accept)
        val low = GuidanceVisualPolicy.accept(cloudRes(modelOnly(0.7f)))
        assertEquals(GuidanceVisualPolicy.Rejection.LOW_CLOUD_CONFIDENCE, (low as GuidanceVisualPolicy.Decision.Reject).reason)
    }

    @Test(expected = IllegalArgumentException::class)
    fun groundingBoxWithoutConfidenceIsRefused() {
        PerceptionCandidate("x", null, setOf(EvidenceSource.CLOUD_GROUNDING), box(0, 0, 10, 10), localConfidence = 0f,
            interactivity = Interactivity.VISUAL_CONTROL, observation = o)
    }

    @Test(expected = IllegalArgumentException::class)
    fun cloudSelectionStillCannotSupplyGeometry() {
        PerceptionCandidate("x", null, setOf(EvidenceSource.ACCESSIBILITY), box(0, 0, 10, 10), localConfidence = 0.5f, observation = o,
            provenance = listOf(Evidence(EvidenceSource.CLOUD_VISION, 0.9f, boxPx = box(0, 0, 10, 10))))
    }

    @Test
    fun geometryGateHandlesInsetsRotationAndStaleness() {
        val c = modelOnly(0.9f, box(470, 10, 520, 60))
        val insets = CardPlacement.Insets(statusBarTop = 30f)
        val ok = CandidateValidator.validate(c, o, now, insets) as CandidateValidator.Result.Validated
        assertEquals(30f, ok.box.top) // clipped to the safe area, not drawn under the status bar
        val hidden = CandidateValidator.validate(modelOnly(0.9f, box(470, 0, 520, 25)), o, now, insets)
        assertEquals(TargetGeometryValidator.Reason.CLIPPED, (hidden as CandidateValidator.Result.Rejected).geometry)
        val rotated = CandidateValidator.validate(c, o.copy(rotation = 90, displayWidthPx = 1200, displayHeightPx = 540), now)
        assertEquals(CandidateValidator.RejectReason.STALE, (rotated as CandidateValidator.Result.Rejected).reason)
        val scrolled = CandidateValidator.validate(c, o.copy(scrollKey = "s2"), now)
        assertEquals(CandidateValidator.RejectReason.STALE, (scrolled as CandidateValidator.Result.Rejected).reason)
    }

    // ---- protocol -----------------------------------------------------------------------------------

    private fun reply(status: String = "target_found", target: JSONObject? = targetJson(), obsId: String = "k") = JSONObject().apply {
        put("status", status); put("reason", status); put("observation_id", obsId)
        put("target", target ?: JSONObject.NULL); put("instruction", "Tap the gear at the top right."); put("task_complete", false)
    }

    private fun targetJson(y0: Int = 30, x0: Int = 850, y1: Int = 80, x1: Int = 960, conf: Double = 0.9, cid: Any = JSONObject.NULL) =
        JSONObject().apply {
            put("name", "Settings"); put("element_type", "icon_button"); put("coordinate_space", "normalized_0_1000")
            put("bounding_box", JSONObject().apply { put("y_min", y0); put("x_min", x0); put("y_max", y1); put("x_max", x1) })
            put("confidence", conf); put("candidate_id", cid)
        }

    @Test
    fun replyParsingIsStrict() {
        val ok = VisionGroundProtocol.parseReply(reply())!!
        assertEquals(nb(30, 850, 80, 960), ok.target!!.box)
        assertEquals("Tap the gear at the top right.", ok.instruction)
        assertNull(VisionGroundProtocol.parseReply(reply(status = "clicked")))
        assertNull(VisionGroundProtocol.parseReply(reply(target = null)))
        assertNull(VisionGroundProtocol.parseReply(reply(target = targetJson(x1 = 1200))))
        assertNull(VisionGroundProtocol.parseReply(reply(target = targetJson(y0 = 90, y1 = 80))))
        assertNull(VisionGroundProtocol.parseReply(reply(target = targetJson(conf = 1.5))))
        assertNull(VisionGroundProtocol.parseReply(reply(target = targetJson().put("coordinate_space", "pixels"))))
        assertNull(VisionGroundProtocol.parseReply(reply(obsId = "")))
        assertNull(VisionGroundProtocol.parseReply(reply(target = targetJson(cid = "bad id!")))!!.target!!.candidateId)
        val notFound = VisionGroundProtocol.parseReply(reply(status = "target_not_found", target = null))!!
        assertNull(notFound.target)
    }

    // ---- end to end (mocked transport) -----------------------------------------------------------

    private fun canvas() = SyntheticFrames.Canvas(540, 1200)
        .rect(120, 700, 420, 760, SyntheticFrames.GREY)
        .rect(150, 720, 160, 740).rect(170, 720, 180, 740).rect(190, 720, 200, 740)
        .rect(420, 1100, 480, 1160)

    private val textLine = OcrLine("Book ride", box(140, 712, 210, 748), 0.95f)
    private val iconBox = box(420, 1100, 480, 1160)
    private fun fused() = EvidenceFuser.fuse(
        o, emptyList(), emptyList(),
        listOf(VisualRegion(box(120, 700, 420, 760), VisualRegion.Kind.BUTTON, 0.35f), VisualRegion(iconBox, VisualRegion.Kind.ICON, 0.45f)),
    )

    private fun inputs(consent: Boolean = true) =
        CloudVisionGate.Inputs(
            consent, if (consent) "2026-12-09" else null, true, 34, false, false, true, 0,
            screenPolicy = PolicyFixtures.allowAllText(o),
        )

    private class FakeTransport(private val reply: (VisionGroundPayload) -> VisionGroundReply?) : VisionGroundTransport {
        var calls = 0
        var last: VisionGroundPayload? = null
        override fun ground(payload: VisionGroundPayload): VisionGroundReply? {
            calls++
            last = payload
            return reply(payload)
        }
    }

    /** A "model" that boxes [display] in the uploaded crop's own normalized coordinates. */
    private fun boxing(display: CardPlacement.RectF, conf: Float = 0.9f, status: String = "target_found", reason: String = status) =
        FakeTransport { p ->
            val c = p.crop.cropDisplayPx!!
            fun nx(v: Float) = ((v - c.left) / (c.right - c.left) * 1000f).toInt().coerceIn(0, 1000)
            fun ny(v: Float) = ((v - c.top) / (c.bottom - c.top) * 1000f).toInt().coerceIn(0, 1000)
            val t = VisionGroundTarget(nb(ny(display.top), nx(display.left), ny(display.bottom), nx(display.right)), conf, null, "icon_button")
            VisionGroundReply(
                status, reason, p.observationId, t.takeIf { status == "target_found" }, "Tap it", null, false, false,
                imageSha256 = SENT_SHA, sentImageSha256 = SENT_SHA,
            )
        }

    private fun selector(
        t: VisionGroundTransport,
        engine: OcrEngine = MockOcrEngine(listOf(textLine), verified = true),
        consent: Boolean = true,
        fallback: PerceptionCoordinator.CloudSelectionStage? = null,
        outcomes: MutableList<String> = mutableListOf(),
    ) = CloudGroundingSelector(
        fused = fused(), frame = canvas().frame(o), ocrEngine = engine, ocrResult = OcrResult.Success(listOf(textLine), "mock-ocr", o),
        protectedBoxesPx = emptyList(), gateInputs = { inputs(consent) }, consentStillGranted = { consent },
        liveScreen = { CloudVisionGate.LiveScreen.SAME_SCREEN }, transport = t,
        context = CloudGroundingSelector.TaskContext("t1", "book a ride", "ta", "com.example.app", listOf("Opened the app")),
        fallback = fallback, onOutcome = { outcomes += it },
    )

    private val notFound = PerceptionResolution(PerceptionResolution.Status.NOT_FOUND, null, level = PerceptionResolution.Level.LOCAL_VISUAL)
    private val spec = TargetSpecDto(labels = listOf("Menu"))

    @Test
    fun screenshotToOverlayPathResolvesTheIconWithDeviceGeometry() {
        val t = boxing(iconBox)
        val res = selector(t).select(spec, notFound, o)!!
        assertEquals(1, t.calls)
        assertEquals(PerceptionResolution.Level.CLOUD_VISION, res.level)
        assertEquals("ground_box_matches_device", res.reason)
        val target = res.target!!
        assertEquals(fused().candidates.single { it.boundsPx == iconBox }.boundsPx, target.boundsPx)
        val accepted = GuidanceVisualPolicy.accept(res) as GuidanceVisualPolicy.Decision.Accept
        val drawn = CandidateValidator.validate(accepted.candidate, o, now) as CandidateValidator.Result.Validated
        assertEquals(iconBox, drawn.box)
        // What travelled: redacted crop + marks + task text; no OCR text, no display geometry.
        val json = VisionGroundProtocol.requestJson(t.last!!, "AA==")
        assertEquals("book a ride", json.getString("task"))
        assertEquals("ta", json.getString("language"))
        assertFalse(json.toString().contains("Book ride"))
        assertFalse(json.has("bounds") || json.has("display_width"))
    }

    @Test
    fun unresolvedAndStaleRepliesDefer() {
        val out = mutableListOf<String>()
        assertNull(selector(boxing(iconBox, status = "target_not_found"), outcomes = out).select(spec, notFound, o))
        assertTrue("ground_target_not_found" in out)
        assertNull(selector(boxing(iconBox, status = "ambiguous")).select(spec, notFound, o))
        val stale = FakeTransport { p -> VisionGroundReply("target_found", "x", p.observationId + "-old", null, null, null, false, false) }
        assertNull(selector(stale, outcomes = out).select(spec, notFound, o))
        assertTrue("stale_reply" in out)
        assertNull(selector(FakeTransport { throw IllegalStateException("socket") }).select(spec, notFound, o))
    }

    @Test
    fun serverWithoutGroundingFallsBackToCandidateSelection() {
        var fallbackCalls = 0
        val fallback = PerceptionCoordinator.CloudSelectionStage { _, _, _ -> fallbackCalls++; null }
        val t = boxing(iconBox, status = "analysis_failed", reason = "provider_not_configured")
        selector(t, fallback = fallback).select(spec, notFound, o)
        assertEquals(1, fallbackCalls)
        selector(boxing(iconBox, status = "refused", reason = "consent_outdated"), fallback = fallback).select(spec, notFound, o)
        assertEquals(2, fallbackCalls) // older consent still covers candidate selection
        // Selective Cloud Vision (2026-12-13): a Gemini timeout hands the turn to Groq selection (per-task cap still bounds spend).
        selector(boxing(iconBox, status = "analysis_failed", reason = "timeout"), fallback = fallback).select(spec, notFound, o)
        assertEquals(3, fallbackCalls)
        selector(boxing(iconBox, status = "analysis_failed", reason = "provider_bad_request"), fallback = fallback).select(spec, notFound, o)
        assertEquals(3, fallbackCalls) // a request the provider rejected is not retried elsewhere
    }

    @Test
    fun nothingLeavesThePhoneWithoutConsentOrVerifiedRedaction() {
        val t = FakeTransport { error("must not be called") }
        val out = mutableListOf<String>()
        assertNull(selector(t, consent = false, outcomes = out).select(spec, notFound, o))
        assertNull(selector(t, engine = MockOcrEngine(listOf(textLine), verified = false), outcomes = out).select(spec, notFound, o))
        assertEquals(0, t.calls)
        assertTrue(out.any { it.startsWith("gate_consent") })
        assertTrue(out.any { it == "redaction_ocr_engine_not_verified" })
    }

    @Test
    fun redactedCropCarriesItsDisplayRectangle() {
        val r = ScreenshotRedactor.redact(canvas().frame(o), MockOcrEngine(listOf(textLine), verified = true),
            OcrResult.Success(listOf(textLine), "mock-ocr", o), fused().candidates) as ScreenshotRedactor.Result.Redacted
        val crop = r.cropDisplayPx
        assertNotNull(crop)
        assertTrue(crop!!.left <= 120f && crop.right >= 480f && crop.top <= 700f && crop.bottom >= 1160f)
    }
}
