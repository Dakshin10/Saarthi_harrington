package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.perception.PerceptionFixtures.obs
import ai.saarthi.perception.SyntheticFrames.box
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * Gemini-only demo path: when Gemini cannot answer and the server forbids fallback, the phone never hands
 * the turn to another provider, never shows a guessed or old box, and tells the user (retry or stop).
 */
class GeminiOnlyFailureTest {
    private companion object {
        val SHA = "cd".repeat(32)
    }

    private val o = obs(w = 540, h = 1200)
    private val buttonBox = box(120, 700, 420, 760)
    private val textLine = OcrLine("Book ride", box(140, 712, 210, 748), 0.95f)

    private fun frame() = SyntheticFrames.Canvas(540, 1200)
        .rect(120, 700, 420, 760, SyntheticFrames.GREY)
        .rect(150, 720, 160, 740).rect(170, 720, 180, 740)

    private fun fused() = EvidenceFuser.fuse(
        o, emptyList(), emptyList(), listOf(VisualRegion(buttonBox, VisualRegion.Kind.BUTTON, 0.35f)),
    )

    private val spec = TargetSpecDto(labels = listOf("Book ride"))
    private val notFound = PerceptionResolution(PerceptionResolution.Status.NOT_FOUND, null, level = PerceptionResolution.Level.ACCESSIBILITY)

    private var fallbackCalls = 0
    private val fallback = PerceptionCoordinator.CloudSelectionStage { _, _, _ -> fallbackCalls++; null }

    @Before fun setUp() { CloudGroundingSelector.serverAllowsFallback = true; fallbackCalls = 0 }

    @After fun tearDown() { CloudGroundingSelector.serverAllowsFallback = true }

    private fun failed(p: VisionGroundPayload, reason: String, allowed: Boolean) = VisionGroundReply(
        "analysis_failed", reason, p.observationId, null, null, null, false, false,
        imageSha256 = SHA, sentImageSha256 = SHA, provider = "gemini", fallbackAllowed = allowed,
    )

    private fun selector(
        reply: (VisionGroundPayload) -> VisionGroundReply?,
        decisions: MutableList<VisualStateGate.Decision>,
        outcomes: MutableList<String>,
    ) = CloudGroundingSelector(
        fused = fused(), frame = frame().frame(o), ocrEngine = MockOcrEngine(listOf(textLine), verified = true),
        ocrResult = OcrResult.Success(listOf(textLine), "mock-ocr", o), protectedBoxesPx = emptyList(),
        gateInputs = { CloudVisionGate.Inputs(true, "2026-12-13", true, 34, false, false, true, 0, screenPolicy = PolicyFixtures.allowAllText(o)) },
        consentStillGranted = { true }, liveScreen = { CloudVisionGate.LiveScreen.SAME_SCREEN },
        transport = VisionGroundTransport { p -> reply(p) },
        context = CloudGroundingSelector.TaskContext("t1", "Book a ride", "en", "com.example.ride"),
        fallback = fallback, onOutcome = { outcomes += it }, onStateDecision = { decisions += it },
    )

    @Test fun providerTimeoutWithoutFallbackIsReportedNotSubstituted() {
        val d = mutableListOf<VisualStateGate.Decision>()
        val out = mutableListOf<String>()
        assertNull(selector({ p -> failed(p, "timeout", allowed = false) }, d, out).select(spec, notFound, o))
        assertEquals(0, fallbackCalls)
        assertEquals(VisualStateGate.Decision.Unavailable("ground_timeout"), d.single())
        assertEquals("ground_timeout_no_fallback", out.single())
        assertFalse(CloudGroundingSelector.serverAllowsFallback)
    }

    @Test fun legacyServerStillFallsBack() {
        val d = mutableListOf<VisualStateGate.Decision>()
        val out = mutableListOf<String>()
        selector({ p -> failed(p, "timeout", allowed = true) }, d, out).select(spec, notFound, o)
        assertEquals(1, fallbackCalls)
        assertTrue(d.isEmpty())
    }

    @Test fun transportFailureAfterAGeminiOnlyReplyIsReportedNotSubstituted() {
        CloudGroundingSelector.serverAllowsFallback = false
        val d = mutableListOf<VisualStateGate.Decision>()
        val out = mutableListOf<String>()
        assertNull(selector({ null }, d, out).select(spec, notFound, o))
        assertEquals(0, fallbackCalls)
        assertEquals(VisualStateGate.Decision.Unavailable("transport_failed"), d.single())
        assertEquals("transport_failed_no_fallback", out.single())
    }

    @Test fun badModelOutputIsUnavailableAndShowsNoBox() {
        val d = mutableListOf<VisualStateGate.Decision>()
        val out = mutableListOf<String>()
        assertNull(selector({ p -> failed(p, "invalid_model_output", allowed = false) }, d, out).select(spec, notFound, o))
        assertEquals(0, fallbackCalls)
        assertEquals(VisualStateGate.Decision.Unavailable("invalid_model_output"), d.single())
    }

    @Test fun parsesProviderAndFallbackFlag() {
        val body = JSONObject().put("status", "analysis_failed").put("reason", "timeout").put("observation_id", "k")
            .put("provider", "gemini").put("fallback_allowed", false)
        val r = VisionGroundProtocol.parseReply(body)!!
        assertEquals("gemini", r.provider)
        assertFalse(r.fallbackAllowed)
        val old = VisionGroundProtocol.parseReply(JSONObject().put("status", "target_not_found").put("reason", "x").put("observation_id", "k"))!!
        assertNull(old.provider)
        assertTrue("older servers keep the old behaviour", old.fallbackAllowed)
    }

    @Test fun unavailableSpeechOffersRetryAndStop() {
        val en = VisualStateGate.unavailableSpeech("en")
        assertTrue(en.contains("Repeat") && en.contains("Stop"))
        assertNotEquals(en, VisualStateGate.unavailableSpeech("ta"))
        assertNotEquals(en, VisualStateGate.unavailableSpeech("hi"))
    }
}
