package ai.saarthi.perception

import ai.saarthi.perception.PerceptionFixtures.obs
import ai.saarthi.perception.PolicyFixtures.button
import ai.saarthi.perception.PolicyFixtures.n
import ai.saarthi.perception.SyntheticFrames.box
import ai.saarthi.perception.privacy.ScreenRiskClassifier
import ai.saarthi.session.CompletionGate
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Progress-aware guidance on the phone (master prompt §23): the YouTube-search style flow, status icons,
 * questions about the screen, typing in progress and notification-shade privacy. SYNTHETIC replies and screens:
 * these tests prove the phone's gates, not live Gemini quality and not device behaviour.
 */
class GeminiProgressTest {
    private val box = GroundingFusion.NormalizedBox(40, 120, 110, 880)

    private fun target(name: String = "Search icon", actionable: Boolean = true) =
        VisionGroundTarget(box, 0.93f, null, "icon_button", name = name, description = name, actionable = actionable)

    private fun reply(
        status: String = "target_not_found",
        reason: String = "task_complete",
        outcome: String? = "VERIFIED_COMPLETE",
        progress: String? = "GOAL_ACHIEVED",
        evidence: List<String> = listOf("Search box shows the query", "List of video results"),
        taskComplete: Boolean = true,
        instruction: String? = "Your search is done.",
        nextAction: String = "NONE",
        target: VisionGroundTarget? = null,
    ) = VisionGroundReply(
        status, reason, "obs", target, instruction, null, taskComplete, false,
        desiredState = "NONE", nextAction = nextAction, outcome = outcome, progress = progress, goalEvidence = evidence,
    )

    // ---- YouTube search: completion needs evidence ------------------------------------------------------

    @Test fun searchResultsWithTwoSignsCompleteTheTask() {
        val d = VisualStateGate.decide(reply(), deviceChecked = null) as VisualStateGate.Decision.Satisfied
        assertTrue("the user just acted: a DONE celebration, not 'already done'", d.verifiedAfterAction)
        assertEquals(2, d.evidence.size)
        // A local goal check that says "not done" still refuses it.
        assertEquals(CompletionGate.Outcome.UNVERIFIED, CompletionGate.decide(CompletionGate.Source.VISUAL_STATE, false))
        assertEquals(CompletionGate.Outcome.VERIFIED, CompletionGate.decide(CompletionGate.Source.VISUAL_STATE, null))
    }

    @Test fun oneSignOrRepeatedSignsAreNotEnough() {
        for (ev in listOf(emptyList(), listOf("results"), listOf("Results", " results "))) {
            val d = VisualStateGate.decide(reply(evidence = ev), null)
            assertTrue("$ev must not complete: $d", d !is VisualStateGate.Decision.Satisfied)
        }
    }

    @Test fun completionWithoutTheGoalLabelIsNotAccepted() {
        val d = VisualStateGate.decide(reply(progress = "EXPECTED_PROGRESS"), null)
        assertTrue(d is VisualStateGate.Decision.Inform && d.reason == "satisfied_unconfirmed")
    }

    @Test fun typingInProgressIsQuiet() {
        val d = VisualStateGate.decide(
            reply(reason = "gesture_required", outcome = "ACTION_REQUIRED", progress = "ACTION_IN_PROGRESS",
                taskComplete = false, evidence = emptyList(), nextAction = "TYPE_TEXT", instruction = "Keep typing."),
            null,
        )
        assertEquals(VisualStateGate.Decision.Suppress("action_in_progress"), d)
    }

    @Test fun progressToANewScreenGivesTheNextGesture() {
        val d = VisualStateGate.decide(
            reply(reason = "gesture_required", outcome = "ACTION_REQUIRED", progress = "EXPECTED_PROGRESS",
                taskComplete = false, evidence = emptyList(), nextAction = "TYPE_TEXT",
                instruction = "Type what you want to find."),
            null,
        )
        assertEquals(VisualStateGate.Decision.Inform("Type what you want to find.", "gesture_required", "TYPE_TEXT"), d)
    }

    @Test fun searchControlIsHighlighted() {
        val d = VisualStateGate.decide(
            reply("target_found", "target_found", "ACTION_REQUIRED", "NEEDS_GUIDANCE", emptyList(), false,
                "Tap the magnifier.", "TAP", target()),
            null,
        )
        assertEquals(VisualStateGate.Decision.Highlight, d)
    }

    // ---- status icons and questions about the screen ----------------------------------------------------

    @Test fun statusIndicatorIsNeverHighlightedAsATap() {
        val d = VisualStateGate.decide(
            reply("target_found", "target_found", "ACTION_REQUIRED", "NEEDS_GUIDANCE", emptyList(), false,
                "Tap the Wi-Fi icon.", "TAP", target("Wi-Fi status icon", actionable = false)),
            null,
        )
        assertTrue("got $d", d is VisualStateGate.Decision.Suppress)
    }

    @Test fun whatIsThisIconIsAnsweredInWords() {
        val d = VisualStateGate.decide(
            reply(reason = "explanation", outcome = "ACTION_REQUIRED", progress = "NEEDS_GUIDANCE", taskComplete = false,
                evidence = emptyList(), nextAction = "EXPLAIN", instruction = "That is the Bluetooth sign."),
            null,
        )
        assertEquals(VisualStateGate.Decision.Inform("That is the Bluetooth sign.", "explanation", "EXPLAIN"), d)
    }

    // ---- wire format ------------------------------------------------------------------------------------

    @Test fun parserReadsProgressEvidenceAndActionable() {
        val body = JSONObject()
            .put("status", "target_found").put("reason", "target_found").put("observation_id", "o1")
            .put("progress", "EXPECTED_PROGRESS").put("next_action", "EXPLAIN").put("prompt_version", "ground-x")
            .put("goal_evidence", JSONArray(listOf("a", "b", "c", "d", "e")))
            .put(
                "target",
                JSONObject().put("coordinate_space", "normalized_0_1000").put("confidence", 0.9).put("element_type", "icon_button")
                    .put("actionable", false)
                    .put("bounding_box", JSONObject().put("y_min", 1).put("x_min", 2).put("y_max", 30).put("x_max", 40)),
            )
        val r = VisionGroundProtocol.parseReply(body)!!
        assertEquals("EXPECTED_PROGRESS", r.progress)
        assertEquals("EXPLAIN", r.nextAction)
        assertEquals(4, r.goalEvidence.size)
        assertFalse(r.target!!.actionable)
        assertEquals("ground-x", r.promptVersion)
    }

    @Test fun unknownProgressIsDroppedAndOldServersStillParse() {
        val body = JSONObject().put("status", "target_not_found").put("reason", "x").put("observation_id", "o1")
            .put("progress", "TOTALLY_DONE")
        val r = VisionGroundProtocol.parseReply(body)!!
        assertNull(r.progress)
        assertTrue(r.goalEvidence.isEmpty())
        assertNull(VisionGroundProtocol.parseReply(JSONObject().put("status", "target_not_found").put("observation_id", "o"))!!.progress)
    }

    @Test fun requestCarriesTheLastInstructionAndWhetherTheUserActed() {
        val o = obs(w = 540, h = 1200)
        val frame = SyntheticFrames.Canvas(540, 1200).rect(120, 700, 420, 760).frame(o)
        val line = OcrLine("Search", box(140, 712, 210, 748), 0.95f, observationId = o)
        val fused = EvidenceFuser.fuse(o, emptyList(), emptyList(), listOf(VisualRegion(box(120, 700, 420, 760), VisualRegion.Kind.BUTTON, 0.4f)))
        val redacted = ScreenshotRedactor.redact(
            frame, MockOcrEngine(listOf(line), verified = true), OcrResult.Success(listOf(line), "mock-ocr", o),
            fused.candidates, emptyList(), plan = PolicyFixtures.allowAllText(o).plan, fullFrame = true,
        ) as ScreenshotRedactor.Result.Redacted
        val ctx = CloudGroundingSelector.TaskContext(
            "t1", "Search YouTube for cat videos", "en", "com.google.android.youtube",
            lastInstruction = "Tap the magnifier at the top right.", lastTarget = "Search icon", userActed = true,
        )
        val json = VisionGroundProtocol.requestJson(VisionGroundPayload("o1", ctx, null, emptyList(), redacted), "AAAA")
        assertEquals("Tap the magnifier at the top right.", json.getString("last_instruction"))
        assertEquals("Search icon", json.getString("last_target"))
        assertTrue(json.getBoolean("user_acted"))
        assertFalse("absent context is not sent", json.has("success_criteria"))
    }

    // ---- notification shade privacy (23.5) -------------------------------------------------------------

    private val shade = obs(pkg = "com.android.systemui", w = 540, h = 1200)
    private fun line(t: String, i: Int, o: ObservationId) = OcrLine(t, box(20, 100 + i * 60, 400, 140 + i * 60), 0.95f, observationId = o)

    private fun planFor(o: ObservationId, nodes: List<ai.saarthi.screen.ScreenNormalizer.RawNode>, vararg texts: String): ScreenRiskClassifier.Result {
        val ocr = OcrResult.Success(texts.mapIndexed { i, t -> line(t, i, o) }, "mock-ocr", o)
        return ScreenRiskClassifier.classify(ScreenRiskClassifier.Evidence(o, nodes, ocr, ocrEngineVerified = true))
    }

    @Test fun shadeKeepsOnlySystemControlWordsAndFillsNotificationText() {
        // Even if the shade is reported as an app window with clickable notification rows.
        val nodes = listOf(button("Mom"), button("Running late, call me"), button("Wi-Fi"), button("Flashlight"))
        val r = planFor(shade, nodes, "Wi-Fi", "Flashlight", "Mom", "Running late, call me", "Bluetooth on")
        assertTrue(r.decision.uploadable)
        val plan = r.plan!!
        assertEquals("only 'Wi-Fi' and 'Flashlight' stay readable", 2, plan.keptLabelLines)
        assertEquals("sender, preview and partial matches are filled", 3, plan.contentLines + plan.privateValueLines)
    }

    @Test fun sameClickableTextOutsideTheShadeStaysAsALabel() {
        val nodes = listOf(button("Mom"), button("Wi-Fi"))
        val r = planFor(obs(pkg = "com.example.contacts", w = 540, h = 1200), nodes, "Mom", "Wi-Fi")
        assertEquals(2, r.plan!!.keptLabelLines)
    }

    @Test fun otpNotificationOnTheShadeStaysOnThePhone() {
        // Shade nodes are system windows: no app tree, so OCR terms decide (fail closed).
        val r = planFor(shade, emptyList(), "Wi-Fi", "Your OTP is 482913")
        assertEquals(ScreenRiskClassifier.Decision.BLOCK_CLOUD, r.decision)
        assertNull(r.plan)
    }

    @Test fun shadeWithoutAnyTextStaysLocal() {
        val r = planFor(shade, listOf(n(text = null, desc = null)))
        assertEquals(ScreenRiskClassifier.Decision.LOCAL_ONLY_UNCERTAIN, r.decision)
    }
}
