package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.overlay.CardPlacement
import ai.saarthi.perception.PerceptionFixtures.obs
import ai.saarthi.perception.SyntheticFrames.box
import ai.saarthi.session.CompletionGate
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * State-aware Gemini guidance on the phone ([VisualStateGate] inside [CloudGroundingSelector]). SYNTHETIC frames
 * and a mocked transport: these tests prove the gate's behaviour, not live Gemini quality.
 */
class GeminiStateAwareTest {
    private companion object {
        val SHA = "cd".repeat(32)
    }

    private val o = obs(w = 540, h = 1200)
    private val tileBox = box(420, 1100, 480, 1160)
    private val buttonBox = box(120, 700, 420, 760)
    private val textLine = OcrLine("Book ride", box(140, 712, 210, 748), 0.95f)

    private fun frame() = SyntheticFrames.Canvas(540, 1200)
        .rect(120, 700, 420, 760, SyntheticFrames.GREY)
        .rect(150, 720, 160, 740).rect(170, 720, 180, 740)
        .rect(420, 1100, 480, 1160)

    private fun fused() = EvidenceFuser.fuse(
        o, emptyList(), emptyList(),
        listOf(VisualRegion(buttonBox, VisualRegion.Kind.BUTTON, 0.35f), VisualRegion(tileBox, VisualRegion.Kind.ICON, 0.45f)),
    )

    private class FakeTransport(private val reply: (VisionGroundPayload) -> VisionGroundReply?) : VisionGroundTransport {
        var calls = 0
        override fun ground(payload: VisionGroundPayload): VisionGroundReply? {
            calls++
            return reply(payload)
        }
    }

    private fun toNorm(p: VisionGroundPayload, d: CardPlacement.RectF): GroundingFusion.NormalizedBox {
        val c = p.crop.cropDisplayPx!!
        fun nx(v: Float) = ((v - c.left) / (c.right - c.left) * 1000f).toInt().coerceIn(0, 1000)
        fun ny(v: Float) = ((v - c.top) / (c.bottom - c.top) * 1000f).toInt().coerceIn(0, 1000)
        return GroundingFusion.NormalizedBox(ny(d.top), nx(d.left), ny(d.bottom), nx(d.right))
    }

    private fun tile(p: VisionGroundPayload, type: String = "toggle") =
        VisionGroundTarget(toNorm(p, tileBox), 0.95f, null, type, name = "Flashlight", description = "Flashlight tile")

    private fun state(observed: String, holds: Boolean = true) =
        VisionStateAssessment("Flashlight", holds, observed, 0.95f, if (observed == "UNKNOWN") emptyList() else listOf("Tile is lit"))

    private fun reply(
        p: VisionGroundPayload,
        status: String = "target_found",
        reason: String = status,
        observed: String = "OFF",
        desired: String = "ON",
        outcome: String = "ACTION_REQUIRED",
        nextAction: String = "TAP",
        taskComplete: Boolean = false,
        instruction: String? = "Tap the flashlight tile.",
        withTarget: Boolean = status == "target_found",
        stateTarget: Boolean = false,
        type: String = "toggle",
    ) = VisionGroundReply(
        status, reason, p.observationId, if (withTarget) tile(p, type) else null, instruction, null, taskComplete, false,
        imageSha256 = SHA, sentImageSha256 = SHA, understoodGoal = "Turn on flashlight", desiredState = desired,
        nextAction = nextAction, stateAssessment = state(observed), outcome = outcome,
        requiresUserAction = outcome == "ACTION_REQUIRED", stateTarget = if (stateTarget) tile(p, type) else null,
    )

    private fun inputs() = CloudVisionGate.Inputs(true, "2026-12-13", true, 34, false, false, true, 0, screenPolicy = PolicyFixtures.allowAllText(o))

    private fun selector(
        t: VisionGroundTransport,
        checked: Boolean? = null,
        decisions: MutableList<VisualStateGate.Decision> = mutableListOf(),
        outcomes: MutableList<String> = mutableListOf(),
    ) = CloudGroundingSelector(
        fused = fused(), frame = frame().frame(o), ocrEngine = MockOcrEngine(listOf(textLine), verified = true),
        ocrResult = OcrResult.Success(listOf(textLine), "mock-ocr", o), protectedBoxesPx = emptyList(),
        gateInputs = { inputs() }, consentStillGranted = { true },
        liveScreen = { CloudVisionGate.LiveScreen.SAME_SCREEN }, transport = t,
        context = CloudGroundingSelector.TaskContext("t1", "Help me turn on my flashlight", "en", "com.android.systemui"),
        onOutcome = { outcomes += it },
        deviceChecked = { c -> if (c.boundsPx == tileBox) checked else null },
        onStateDecision = { decisions += it },
    )

    private val spec = TargetSpecDto(labels = listOf("Flashlight"))
    private val notFound = PerceptionResolution(PerceptionResolution.Status.NOT_FOUND, null, level = PerceptionResolution.Level.ACCESSIBILITY)

    // ---- Scenario A: flashlight already on -------------------------------------------------------------

    @Test fun flashlightAlreadyOnCompletesWithoutATapTarget() {
        val decisions = mutableListOf<VisualStateGate.Decision>()
        val t = FakeTransport { p ->
            reply(p, "target_not_found", "already_satisfied", observed = "ON", outcome = "ALREADY_SATISFIED", nextAction = "NONE",
                taskComplete = true, instruction = "Your flashlight is already switched on.", stateTarget = true)
        }
        assertNull("no highlight", selector(t, checked = true, decisions = decisions).select(spec, notFound, o))
        val d = decisions.single() as VisualStateGate.Decision.Satisfied
        assertEquals("Your flashlight is already switched on.", d.text)
        assertFalse(d.verifiedAfterAction)
        assertEquals(listOf("Tile is lit"), d.evidence)
        assertTrue("the tile itself is checked", d.deviceAgrees)
    }

    @Test fun alreadySatisfiedIsRefusedWhenAccessibilitySaysOtherwise() {
        val decisions = mutableListOf<VisualStateGate.Decision>()
        val t = FakeTransport { p ->
            reply(p, "target_not_found", "already_satisfied", observed = "ON", outcome = "ALREADY_SATISFIED", nextAction = "NONE",
                taskComplete = true, stateTarget = true)
        }
        assertNull(selector(t, checked = false, decisions = decisions).select(spec, notFound, o))
        assertEquals(VisualStateGate.Decision.Suppress("state_conflict"), decisions.single())
        // And a local goal check that fails also refuses a vision completion.
        assertEquals(CompletionGate.Outcome.UNVERIFIED, CompletionGate.decide(CompletionGate.Source.VISUAL_STATE, false))
    }

    // ---- Scenario B: flashlight off ------------------------------------------------------------------------

    @Test fun flashlightOffHighlightsTheActualTile() {
        val t = FakeTransport { p -> reply(p) }
        val res = selector(t, checked = false).select(spec, notFound, o)!!
        assertEquals(tileBox, res.target!!.boundsPx)
        assertEquals(PerceptionResolution.Level.CLOUD_VISION, res.level)
    }

    @Test fun afterTheTapAVerifiedStateCompletes() {
        val decisions = mutableListOf<VisualStateGate.Decision>()
        val t = FakeTransport { p ->
            reply(p, "target_not_found", "task_complete", observed = "ON", outcome = "VERIFIED_COMPLETE", nextAction = "NONE",
                taskComplete = true, stateTarget = true)
        }
        selector(t, checked = true, decisions = decisions).select(spec, notFound, o)
        assertTrue((decisions.single() as VisualStateGate.Decision.Satisfied).verifiedAfterAction)
    }

    // ---- the task Gemini is given ---------------------------------------------------------------------------

    @Test fun theTaskIsWhatTheUserAskedFor() {
        val captions = listOf("Open Settings", "Tap Screen timeout")
        assertEquals("change the screen timeout", CloudGroundingSelector.TaskContext.taskFrom(" change the screen timeout ", captions))
        // Without the user's words (a replayed lesson) the plan's last step says where it leads.
        assertEquals("Tap Screen timeout", CloudGroundingSelector.TaskContext.taskFrom("", captions))
        assertEquals("", CloudGroundingSelector.TaskContext.taskFrom("", emptyList()))
    }

    // ---- never reverse a setting ---------------------------------------------------------------------------

    @Test fun tapIsNeverSuggestedWhenTheDeviceSaysTheToggleIsAlreadyOn() {
        val decisions = mutableListOf<VisualStateGate.Decision>()
        val out = mutableListOf<String>()
        // Gemini could not read the state, but accessibility says the tile is checked.
        val t = FakeTransport { p -> reply(p, observed = "UNKNOWN") }
        assertNull(selector(t, checked = true, decisions = decisions, outcomes = out).select(spec, notFound, o))
        assertEquals(VisualStateGate.Decision.Suppress("tap_would_reverse_state"), decisions.single())
        assertTrue("stategate_tap_would_reverse_state" in out)
    }

    @Test fun offRequestWhenAlreadyOffIsSatisfiedOnlyIfThePhoneAgrees() {
        val r = VisionGroundReply(
            "target_not_found", "already_satisfied", "k", null, "It is already off.", null, true, false,
            desiredState = "OFF", nextAction = "NONE", stateAssessment = state("OFF"), outcome = "ALREADY_SATISFIED",
        )
        assertTrue(VisualStateGate.decide(r, deviceChecked = false) is VisualStateGate.Decision.Satisfied)
        assertEquals(VisualStateGate.Decision.Suppress("state_unverified"), VisualStateGate.decide(r, deviceChecked = null))
    }

    @Test fun conflictingStateEvidenceIsUnknownAndShowsNothing() {
        val decisions = mutableListOf<VisualStateGate.Decision>()
        val t = FakeTransport { p -> reply(p, observed = "OFF") }
        assertNull(selector(t, checked = true, decisions = decisions).select(spec, notFound, o))
        assertEquals(VisualStateGate.Decision.Suppress("state_conflict"), decisions.single())
    }

    @Test fun unknownStateOnAStatefulTileIsNotHighlighted() {
        val decisions = mutableListOf<VisualStateGate.Decision>()
        val t = FakeTransport { p -> reply(p, observed = "UNKNOWN") }
        assertNull(selector(t, checked = null, decisions = decisions).select(spec, notFound, o))
        assertEquals(VisualStateGate.Decision.Suppress("state_unknown"), decisions.single())
    }

    @Test fun navigationTargetsAreNotBlockedByTheSettingState() {
        // A plain button that does not hold the state (for example "Settings") is still highlighted.
        val t = FakeTransport { p ->
            reply(p, observed = "UNKNOWN", type = "icon_button").copy(stateAssessment = state("UNKNOWN", holds = false))
        }
        assertNotNull(selector(t, checked = null).select(spec, notFound, o))
    }

    @Test fun pageOrSizeGoalsAreNotCalledDoneOnTheModelsWord() {
        val r = VisionGroundReply(
            "target_not_found", "already_satisfied", "k", null, "Your text is already the largest size.", null, true, false,
            desiredState = "NONE", stateAssessment = VisionStateAssessment("Font size", false, "UNKNOWN", 0.9f, listOf("Slider at the end")),
            outcome = "ALREADY_SATISFIED",
        )
        // Its sentence says the task is done, so it is not spoken either.
        assertEquals(VisualStateGate.Decision.Suppress("satisfied_unconfirmed"), VisualStateGate.decide(r, null))
    }

    // ---- Scenarios C/D: gestures and replanning ---------------------------------------------------------

    @Test fun closedQuickSettingsGivesAGestureNotABox() {
        val decisions = mutableListOf<VisualStateGate.Decision>()
        val t = FakeTransport { p ->
            reply(p, "target_not_found", "gesture_required", observed = "UNKNOWN", nextAction = "SWIPE_DOWN_FROM_TOP",
                instruction = "Swipe down from the top of the screen.")
        }
        assertNull(selector(t, decisions = decisions).select(spec, notFound, o))
        val d = decisions.single() as VisualStateGate.Decision.Inform
        assertEquals("SWIPE_DOWN_FROM_TOP", d.nextAction)
        assertEquals("Swipe down from the top of the screen.", d.text)
    }

    @Test fun everyObservationIsAnalysedAgainAndOldCoordinatesAreNeverReused() {
        val t = FakeTransport { p -> reply(p) }
        val s = selector(t, checked = false)
        s.select(spec, notFound, o)
        // A new observation of the same app: the old reply is not replayed; a new request is made.
        val o2 = o.copy(frameSeq = o.frameSeq + 1)
        assertNull(s.select(spec, notFound, o2)) // the frame belongs to o, so o2 never leaves the phone
        assertEquals(1, t.calls)
        val stale = FakeTransport { p -> reply(p).copy(observationId = p.observationId + "-old") }
        val out = mutableListOf<String>()
        assertNull(selector(stale, outcomes = out).select(spec, notFound, o))
        assertEquals("stale_reply", out.single())
    }

    // ---- wire protocol -------------------------------------------------------------------------------------

    @Test fun parsesStateFieldsAndFailsSafeOnUnknownValues() {
        val body = JSONObject().apply {
            put("status", "target_not_found"); put("reason", "already_satisfied"); put("observation_id", "k")
            put("image_sha256", SHA); put("task_complete", true); put("instruction", "Already on.")
            put("understood_goal", "Turn on flashlight"); put("desired_state", "ON"); put("next_action", "NONE")
            put("outcome", "ALREADY_SATISFIED"); put("requires_user_action", false)
            put("state_assessment", JSONObject().apply {
                put("subject", "Flashlight"); put("target_holds_state", true); put("observed_state", "ON")
                put("state_confidence", 0.97); put("evidence", JSONArray().put("Tile is lit").put("Label says On"))
            })
            put("state_target", JSONObject().apply {
                put("name", "Flashlight"); put("element_type", "toggle"); put("description", "Flashlight tile")
                put("coordinate_space", "normalized_0_1000"); put("confidence", 0.96); put("candidate_id", JSONObject.NULL)
                put("bounding_box", JSONObject().apply { put("y_min", 120); put("x_min", 340); put("y_max", 210); put("x_max", 430) })
            })
        }
        val r = VisionGroundProtocol.parseReply(body)!!
        assertEquals("ALREADY_SATISFIED", r.outcome)
        assertEquals("ON", r.desiredState)
        assertEquals("ON", r.stateAssessment!!.observedState)
        assertEquals(listOf("Tile is lit", "Label says On"), r.stateAssessment!!.evidence)
        assertEquals("Flashlight", r.stateTarget!!.name)
        assertNull("state target is never a tap target", r.target)
        // Unknown enums fall back to safe defaults; a reading without evidence is UNKNOWN.
        val odd = VisionGroundProtocol.parseReply(
            JSONObject(body.toString()).put("desired_state", "MAYBE").put("next_action", "TAP_TWICE").put("outcome", "DONE")
                .put("state_assessment", JSONObject().put("observed_state", "ON").put("state_confidence", 0.99)),
        )!!
        assertEquals("NONE", odd.desiredState)
        assertEquals("NONE", odd.nextAction)
        assertNull(odd.outcome)
        assertEquals("UNKNOWN", odd.stateAssessment!!.observedState)
        assertTrue(VisualStateGate.decide(odd, null) is VisualStateGate.Decision.Suppress)
    }

    @Test fun olderServerRepliesWithoutStateFieldsBehaveAsBefore() {
        val t = FakeTransport { p ->
            VisionGroundReply("target_found", "target_found", p.observationId, tile(p, "icon_button"), "Tap it", null, false, false,
                imageSha256 = SHA, sentImageSha256 = SHA)
        }
        assertNotNull(selector(t).select(spec, notFound, o))
    }
}
