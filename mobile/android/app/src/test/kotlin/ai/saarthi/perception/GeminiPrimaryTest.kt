package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.overlay.CardPlacement
import ai.saarthi.perception.PerceptionFixtures.el
import ai.saarthi.perception.PerceptionFixtures.obs
import ai.saarthi.perception.PerceptionFixtures.snap
import ai.saarthi.perception.SyntheticFrames.box
import ai.saarthi.perception.privacy.ScreenRiskClassifier
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * D15: Gemini 4 Hydrogen is the primary visual target locator. SYNTHETIC frames and a mocked transport:
 * these tests prove the pipeline's routing, fusion and privacy behaviour, not live Gemini quality.
 */
class GeminiPrimaryTest {
    private companion object {
        val SHA = "cd".repeat(32)
    }

    private val o = obs(w = 540, h = 1200)
    private fun nb(y0: Int, x0: Int, y1: Int, x1: Int) = GroundingFusion.NormalizedBox(y0, x0, y1, x1)

    // ---- coordinator: Gemini runs whatever L1 / L2 found ---------------------------------------------

    private val wifiRow = el("e1", text = "Wi-Fi", bounds = listOf(0.05f, 0.40f, 0.95f, 0.45f)) // 27..513 x 480..540
    private val btRow = el("e2", text = "Bluetooth", bounds = listOf(0.05f, 0.50f, 0.95f, 0.55f)) // 27..513 x 600..660
    private val screen = snap(wifiRow, btRow)
    private val wifiSpec = TargetSpecDto(labels = listOf("Wi-Fi"))

    private class CountingStage(private val answer: (PerceptionResolution) -> PerceptionResolution?) :
        PerceptionCoordinator.CloudSelectionStage {
        var calls = 0
        var seenLocal: PerceptionResolution? = null
        override fun select(spec: TargetSpecDto, local: PerceptionResolution, observation: ObservationId): PerceptionResolution? {
            calls++
            seenLocal = local
            return answer(local)
        }
    }

    private fun cloudAt(b: CardPlacement.RectF, id: String = "g") = PerceptionResolution(
        PerceptionResolution.Status.RESOLVED,
        PerceptionCandidate(
            id = id, label = null, sources = setOf(EvidenceSource.CLOUD_GROUNDING), boundsPx = b, localConfidence = 0f,
            modelSelectionConfidence = 0.95f, interactivity = Interactivity.VISUAL_CONTROL, observation = o,
            provenance = listOf(Evidence(EvidenceSource.CLOUD_GROUNDING, 0.95f, boxPx = b)),
        ),
        level = PerceptionResolution.Level.CLOUD_VISION,
        reason = "ground_model_only",
    )

    @Test fun geminiRunsEvenWhenAccessibilityResolvesAndConfirmsIt() {
        val a11y = PerceptionCoordinator.resolveAccessibility(wifiSpec, screen, o)
        assertEquals(PerceptionResolution.Status.RESOLVED, a11y.status)
        val stage = CountingStage { cloudAt(box(30, 482, 510, 538)) }
        val res = PerceptionCoordinator(cloudSelection = stage, cloudPrimary = true).resolve(wifiSpec, screen, o)
        assertEquals(1, stage.calls)
        assertEquals(PerceptionResolution.Level.ACCESSIBILITY, stage.seenLocal!!.level)
        // Same control: native accessibility geometry is kept, confirmed by Gemini.
        assertEquals(PerceptionResolution.Level.ACCESSIBILITY, res.level)
        assertEquals("cloud_confirmed", res.reason)
        assertEquals(a11y.target!!.boundsPx, res.target!!.boundsPx)
    }

    @Test fun legacyModeStillSkipsTheCloudWhenAccessibilityResolves() {
        val stage = CountingStage { cloudAt(box(30, 482, 510, 538)) }
        PerceptionCoordinator(cloudSelection = stage).resolve(wifiSpec, screen, o)
        assertEquals(0, stage.calls)
    }

    @Test fun accessibilityGeometryIsNotOverwrittenWhenGeminiDisagrees() {
        val a11y = PerceptionCoordinator.resolveAccessibility(wifiSpec, screen, o)
        val stage = CountingStage { cloudAt(box(30, 602, 510, 658)) } // the Bluetooth row
        val res = PerceptionCoordinator(cloudSelection = stage, cloudPrimary = true).resolve(wifiSpec, screen, o)
        assertEquals(1, stage.calls)
        assertEquals("cloud_disagrees", res.reason)
        assertEquals(a11y.target!!.boundsPx, res.target!!.boundsPx)
    }

    @Test fun geminiRunsWhenLocalOcrResolvesAndOverridesAWeakerVisualGuess() {
        val ocrHit = PerceptionResolution(
            PerceptionResolution.Status.RESOLVED,
            PerceptionCandidate(
                id = "c1-o0", label = "Captions", sources = setOf(EvidenceSource.LOCAL_OCR), boundsPx = box(100, 300, 300, 340),
                localConfidence = 0.8f, interactivity = Interactivity.TEXT_ONLY, observation = o,
            ),
            level = PerceptionResolution.Level.LOCAL_VISUAL,
        )
        val l2 = PerceptionCoordinator.LocalVisualStage { _, _, _ -> ocrHit }
        val stage = CountingStage { cloudAt(box(420, 1100, 480, 1160)) }
        val res = PerceptionCoordinator(l2, stage, cloudPrimary = true).resolve(TargetSpecDto(labels = listOf("Captions")), snap(), o)
        assertEquals(1, stage.calls)
        assertSame(ocrHit, stage.seenLocal)
        assertEquals(PerceptionResolution.Level.CLOUD_VISION, res.level)
        assertEquals("ground_model_only_over_local", res.reason)
    }

    @Test fun geminiFailureLeavesLocalGuidanceUnchanged() {
        val a11y = PerceptionCoordinator.resolveAccessibility(wifiSpec, screen, o)
        for (answer in listOf<PerceptionResolution?>(
            null,
            PerceptionResolution(PerceptionResolution.Status.NOT_FOUND, null, level = PerceptionResolution.Level.CLOUD_VISION),
        )) {
            val res = PerceptionCoordinator(cloudSelection = CountingStage { answer }, cloudPrimary = true).resolve(wifiSpec, screen, o)
            assertEquals(a11y, res)
        }
    }

    @Test fun nothingLocalThenGeminiDecides() {
        val res = PerceptionCoordinator.reconcile(
            PerceptionResolution(PerceptionResolution.Status.NOT_FOUND, null, level = PerceptionResolution.Level.ACCESSIBILITY),
            cloudAt(box(420, 1100, 480, 1160)),
        )
        assertEquals(PerceptionResolution.Level.CLOUD_VISION, res.level)
    }

    // ---- selector: whole frame, named targets, alternatives, binding -----------------------------------

    private val textLine = OcrLine("Book ride", box(140, 712, 210, 748), 0.95f)
    private val iconBox = box(420, 1100, 480, 1160)
    private val buttonBox = box(120, 700, 420, 760)

    /** Two text strokes covered by OCR, nothing else drawn: no device candidate is needed. */
    private fun plainFrame() = SyntheticFrames.Canvas(540, 1200).rect(150, 720, 160, 740).rect(170, 720, 180, 740)

    private fun iconFrame() = SyntheticFrames.Canvas(540, 1200)
        .rect(120, 700, 420, 760, SyntheticFrames.GREY)
        .rect(150, 720, 160, 740).rect(170, 720, 180, 740)
        .rect(420, 1100, 480, 1160)

    private fun detectorFused() = EvidenceFuser.fuse(
        o, emptyList(), emptyList(),
        listOf(VisualRegion(buttonBox, VisualRegion.Kind.BUTTON, 0.35f), VisualRegion(iconBox, VisualRegion.Kind.ICON, 0.45f)),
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

    private fun toNorm(p: VisionGroundPayload, d: CardPlacement.RectF): GroundingFusion.NormalizedBox {
        val c = p.crop.cropDisplayPx!!
        fun nx(v: Float) = ((v - c.left) / (c.right - c.left) * 1000f).toInt().coerceIn(0, 1000)
        fun ny(v: Float) = ((v - c.top) / (c.bottom - c.top) * 1000f).toInt().coerceIn(0, 1000)
        return nb(ny(d.top), nx(d.left), ny(d.bottom), nx(d.right))
    }

    private fun named(p: VisionGroundPayload, name: String, d: CardPlacement.RectF, conf: Float = 0.9f) =
        VisionGroundTarget(toNorm(p, d), conf, null, "icon_button", name = name, description = "$name control")

    private fun replyOf(
        p: VisionGroundPayload,
        status: String,
        target: VisionGroundTarget? = null,
        alternatives: List<VisionGroundTarget> = emptyList(),
        echoed: String? = SHA,
        obsId: String = p.observationId,
    ) = VisionGroundReply(
        status, status, obsId, target, "Tap it", null, false, false,
        alternatives = alternatives, imageSha256 = echoed, sentImageSha256 = SHA,
    )

    private fun inputs(consent: Boolean = true, policy: ScreenRiskClassifier.Result? = PolicyFixtures.allowAllText(o)) =
        CloudVisionGate.Inputs(consent, if (consent) "2026-12-13" else null, true, 34, false, false, true, 0, screenPolicy = policy)

    private fun selector(
        t: VisionGroundTransport,
        fused: EvidenceFuser.Fused = detectorFused(),
        frame: SyntheticFrames.Canvas = iconFrame(),
        consent: Boolean = true,
        policy: ScreenRiskClassifier.Result? = PolicyFixtures.allowAllText(o),
        outcomes: MutableList<String> = mutableListOf(),
    ) = CloudGroundingSelector(
        fused = fused, frame = frame.frame(o), ocrEngine = MockOcrEngine(listOf(textLine), verified = true),
        ocrResult = OcrResult.Success(listOf(textLine), "mock-ocr", o), protectedBoxesPx = emptyList(),
        gateInputs = { inputs(consent, policy) }, consentStillGranted = { consent },
        liveScreen = { CloudVisionGate.LiveScreen.SAME_SCREEN }, transport = t,
        context = CloudGroundingSelector.TaskContext("t1", "turn on wifi", "en", "com.android.settings"),
        onOutcome = { outcomes += it },
    )

    private val spec = TargetSpecDto(labels = listOf("Wi-Fi"))
    private val notFound = PerceptionResolution(PerceptionResolution.Status.NOT_FOUND, null, level = PerceptionResolution.Level.ACCESSIBILITY)

    @Test fun geminiLocatesAnUnlabelledIconWithNoDeviceCandidateOnTheWholeFrame() {
        val icon = box(400, 900, 460, 960)
        val t = FakeTransport { p -> replyOf(p, "target_found", named(p, "Wi-Fi icon", icon, 0.92f)) }
        val empty = EvidenceFuser.fuse(o, emptyList(), emptyList(), emptyList())
        val res = selector(t, fused = empty, frame = plainFrame()).select(spec, notFound, o)!!
        assertEquals(1, t.calls)
        // The whole screen travelled (no candidate to crop around), with no marks.
        assertEquals(CardPlacement.RectF(0f, 0f, 540f, 1200f), t.last!!.crop.cropDisplayPx)
        assertTrue(t.last!!.candidates.isEmpty())
        assertEquals("ground_model_only", res.reason)
        val b = res.target!!.boundsPx!!
        assertTrue(kotlin.math.abs(b.left - 400f) < 2f && kotlin.math.abs(b.bottom - 960f) < 2f)
        val accepted = GuidanceVisualPolicy.accept(res) as GuidanceVisualPolicy.Decision.Accept
        assertTrue(CandidateValidator.validate(accepted.candidate, o, 1_500L) is CandidateValidator.Result.Validated)
    }

    @Test fun iconWithoutAccessibilityLabelSnapsToTheDetectorBox() {
        val t = FakeTransport { p -> replyOf(p, "target_found", named(p, "Wi-Fi icon", iconBox)) }
        val res = selector(t).select(spec, notFound, o)!!
        assertEquals("ground_box_matches_device", res.reason)
        assertEquals(iconBox, res.target!!.boundsPx)
    }

    @Test fun replyCarriesNameTypeDescriptionAndAlternatives() {
        val body = JSONObject().apply {
            put("status", "target_found"); put("reason", "target_found"); put("observation_id", "k")
            put("image_sha256", SHA)
            put("target", targetJson("Wi-Fi icon", 120, 340, 210, 430, 0.96))
            put("alternatives", JSONArray().put(targetJson("Bluetooth icon", 120, 450, 210, 540, 0.4)).put(targetJson("bad", 300, 0, 100, 50, 0.3)))
        }
        val r = VisionGroundProtocol.parseReply(body)!!
        assertEquals("Wi-Fi icon", r.target!!.name)
        assertEquals("Wi-Fi icon control", r.target!!.description)
        assertEquals(nb(120, 340, 210, 430), r.target!!.box)
        assertEquals(0.96f, r.target!!.confidence, 1e-6f)
        assertEquals(listOf("Bluetooth icon"), r.alternatives.map { it.name }) // the bad box is dropped, not repaired
        assertEquals(SHA, r.imageSha256)
        // Out-of-range or misordered target: the whole reply is refused.
        assertNull(VisionGroundProtocol.parseReply(JSONObject(body.toString()).put("target", targetJson("x", 0, 0, 10, 1001, 0.9))))
        assertNull(VisionGroundProtocol.parseReply(JSONObject(body.toString()).put("target", targetJson("x", 50, 0, 10, 100, 0.9))))
    }

    private fun targetJson(name: String, y0: Int, x0: Int, y1: Int, x1: Int, conf: Double) = JSONObject().apply {
        put("name", name); put("element_type", "icon_button"); put("description", "$name control")
        put("coordinate_space", "normalized_0_1000"); put("confidence", conf); put("candidate_id", JSONObject.NULL)
        put("bounding_box", JSONObject().apply { put("y_min", y0); put("x_min", x0); put("y_max", y1); put("x_max", x1) })
    }

    @Test fun ambiguousAlternativesOnDifferentControlsHighlightNothing() {
        val out = mutableListOf<String>()
        val t = FakeTransport { p -> replyOf(p, "ambiguous", alternatives = listOf(named(p, "Icon", iconBox), named(p, "Button", buttonBox))) }
        assertNull(selector(t, outcomes = out).select(spec, notFound, o))
        assertTrue("fusion_ambiguous" in out)
    }

    @Test fun ambiguousAlternativesOnTheSameControlResolveToIt() {
        val inset = box(125, 703, 415, 757)
        val t = FakeTransport { p -> replyOf(p, "ambiguous", alternatives = listOf(named(p, "Book", buttonBox, 0.6f), named(p, "Book ride", inset, 0.55f))) }
        val res = selector(t).select(spec, notFound, o)!!
        assertEquals("ground_alternatives_agree", res.reason)
        assertEquals(buttonBox, res.target!!.boundsPx)
    }

    @Test fun staleObservationsAndForeignImagesAreDropped() {
        val out = mutableListOf<String>()
        val oldObs = FakeTransport { p -> replyOf(p, "target_found", named(p, "x", iconBox), obsId = p.observationId + "-old") }
        assertNull(selector(oldObs, outcomes = out).select(spec, notFound, o))
        val otherImage = FakeTransport { p -> replyOf(p, "target_found", named(p, "x", iconBox), echoed = "ef".repeat(32)) }
        assertNull(selector(otherImage, outcomes = out).select(spec, notFound, o))
        val noEcho = FakeTransport { p -> replyOf(p, "target_found", named(p, "x", iconBox), echoed = null) }
        assertNull(selector(noEcho, outcomes = out).select(spec, notFound, o))
        assertEquals(listOf("stale_reply", "stale_reply_image", "stale_reply_image"), out)
        // A request for a newer observation than the analysed frame never leaves the phone.
        val never = FakeTransport { error("must not be called") }
        assertNull(selector(never, outcomes = out).select(spec, notFound, o.copy(frameSeq = 2)))
        assertEquals(0, never.calls)
        assertEquals("stale_observation", out.last())
    }

    @Test fun geminiTimeoutKeepsLocalGuidance() {
        val a11y = PerceptionCoordinator.resolveAccessibility(wifiSpec, screen, o)
        val t = FakeTransport { p -> replyOf(p, "analysis_failed").copy(reason = "timeout") }
        val stage = selector(t) // no Groq fallback configured here
        val res = PerceptionCoordinator(cloudSelection = stage, cloudPrimary = true).resolve(wifiSpec, screen, o)
        assertEquals(1, t.calls)
        assertEquals(a11y, res)
    }

    @Test fun sensitiveUncertainOrUnconsentedScreensNeverReachGemini() {
        val t = FakeTransport { error("must not be called") }
        val out = mutableListOf<String>()
        val blocked = ScreenRiskClassifier.Result(
            ScreenRiskClassifier.Decision.BLOCK_CLOUD, listOf(ScreenRiskClassifier.Reason.PASSWORD_FIELD), o, plan = null,
        )
        val uncertain = ScreenRiskClassifier.Result(
            ScreenRiskClassifier.Decision.LOCAL_ONLY_UNCERTAIN, listOf(ScreenRiskClassifier.Reason.OCR_FAILED), o, plan = null,
        )
        assertNull(selector(t, policy = blocked, outcomes = out).select(spec, notFound, o))
        assertNull(selector(t, policy = uncertain, outcomes = out).select(spec, notFound, o))
        assertNull(selector(t, policy = null, outcomes = out).select(spec, notFound, o))
        assertNull(selector(t, consent = false, outcomes = out).select(spec, notFound, o))
        assertEquals(0, t.calls)
        assertEquals(4, out.count { it.startsWith("gate_") })
        // And in primary mode the coordinator still returns the local answer.
        val a11y = PerceptionCoordinator.resolveAccessibility(wifiSpec, screen, o)
        val res = PerceptionCoordinator(cloudSelection = selector(t, policy = blocked), cloudPrimary = true).resolve(wifiSpec, screen, o)
        assertEquals(a11y, res)
    }
}
