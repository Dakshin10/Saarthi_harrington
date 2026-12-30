package ai.saarthi.action

import ai.saarthi.action.core.ActStep
import ai.saarthi.action.core.FoundApp
import ai.saarthi.action.core.LocalActionSafety
import ai.saarthi.action.core.StepAction
import ai.saarthi.action.core.ActionRunCore
import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.ConfirmDetails
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.SnapshotView
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ActionRunCoreTest {
    private lateinit var exec: FakeActionExecutor
    private lateinit var sched: ManualScheduler
    private lateinit var ui: RecordingUi
    private lateinit var prompter: ScriptedPrompter
    private lateinit var launcher: RecordingLauncher
    private val sent = mutableListOf<JSONObject>()
    private var seq = 10

    /** What the phone "sees": tests swap this to change the screen between steps. */
    private var screenNow: SnapshotView? = null
    private var captures = 0
    private var grounded: Pair<Float, Float>? = null
    private var deferGround = false
    private var answerGround: ((Pair<Float, Float>?) -> Unit)? = null
    private var changeScreenWhileLooking = false
    private val replays = mutableListOf<JSONArray>()
    private lateinit var core: ActionRunCore
    private val torchAsked = mutableListOf<Boolean>()
    private var torchWorks = true

    private val chat = view(
        "snap_chat", "com.whatsapp",
        el("e0", "Type a message", role = "edit_text", row = 0),
        el("e1", "Send", role = "image_button", row = 1),
        el("e2", "Attach", role = "image_button", row = 2),
        el("e3", "Voice call", role = "image_button", row = 3),
    )

    @Before
    fun setUp() {
        exec = FakeActionExecutor()
        sched = ManualScheduler()
        ui = RecordingUi()
        prompter = ScriptedPrompter()
        launcher = RecordingLauncher()
        sent.clear()
        screenNow = chat
        grounded = null
        changeScreenWhileLooking = false
        core = newCore()
    }

    private fun newCore(opensFirst: Boolean = false, guided: Boolean = false) =
        ActionRunCore(
            executor = exec,
            screen = {
                captures++
                screenNow?.copy(snapshotId = "${screenNow!!.snapshotId}#$captures", capturedAtMs = sched.now)
            },
            link = { sent += it },
            prompter = prompter,
            ui = ui,
            launcher = launcher,
            scheduler = sched,
            nextSeq = { ++seq },
            grounder = { _, _, result ->
                if (changeScreenWhileLooking) screenNow = chat.copy(packageName = "com.example.other")
                if (deferGround) answerGround = result else result(grounded)
            },
            teachBack = { steps, _ -> replays += steps },
            torch = { on, result ->
                torchAsked += on
                result(torchWorks)
            },
            guided = guided,
            opensFirst = opensFirst,
        )

    private fun startRun(goal: String = "send good morning to Ravi", vision: Boolean = false): String {
        assertTrue(core.start(goal, "ta", vision, "2026-12-18", 330))
        val start = sent.last()
        assertEquals("action_start", start.getString("type"))
        return start.getJSONObject("screen").getString("snapshot_id")
    }

    private fun command(
        snapshotId: String,
        vararg steps: JSONObject,
        id: String = "run1.c1",
        confirm: Boolean = false,
    ) = JSONObject()
        .put("type", if (confirm) "confirm_action" else "action_step")
        .put("run_id", "run1").put("command_id", id).put("snapshot_id", snapshotId)
        .put("rung", "tree").put("steps", JSONArray(steps.toList()))
        .put("requires_confirm", confirm).put("speech_text", "Doing it").put("caption_text", "Doing it")

    private fun tap(id: String) = JSONObject().put("action", "tap").put("element_id", id)

    private fun result(): JSONObject = sent.last { it.getString("type") == "action_result" }

    @Test
    fun chunkOfThreeRunsInOrderAndReportsWithAFreshScreen() {
        val snap = startRun()
        core.onServerMessage(
            command(
                snap,
                JSONObject().put("action", "type_text").put("element_id", "e0").put("text", "good morning"),
                tap("e2"),
                JSONObject().put("action", "scroll_down"),
            ),
        )
        sched.drain()
        assertEquals(listOf("tap(540,576)", "type(good morning)", "tap(540,1056)", "swipe(1680->720)"), exec.calls)
        val r = result()
        assertEquals("DONE", r.getString("outcome"))
        assertEquals(3, r.getInt("executed"))
        assertTrue(r.getJSONObject("screen").getString("snapshot_id") != snap)
        assertEquals(ActionRunCore.State.AWAITING_SERVER, core.state)
    }

    private fun torch(on: Any?) = JSONObject().put("action", "open_intent")
        .put("intent", JSONObject().put("kind", "SET_TORCH").put("on", on))

    @Test
    fun theTorchIsDoneOnlyWhenItsStateWasSeenToChange() {
        core.onServerMessage(command(startRun("turn on the torch"), torch(true)))
        sched.drain()
        assertEquals(listOf(true), torchAsked)
        assertEquals("DONE", result().getString("outcome"))
        torchWorks = false
        core.onServerMessage(command(result().getJSONObject("screen").getString("snapshot_id"), torch(false), id = "run1.c2"))
        sched.drain()
        assertEquals("REFUSED", result().getString("outcome"))
        assertEquals("torch_not_confirmed", result().getString("reason_code"))
        assertTrue(launcher.opened.isEmpty())
    }

    @Test
    fun aTorchStepWithoutOnOrOffIsRejected() {
        core.onServerMessage(command(startRun("torch"), torch("yes")))
        sched.drain()
        assertEquals("INVALID", result().getString("outcome"))
        assertTrue(torchAsked.isEmpty())
    }

    @Test
    fun aSliderIsMovedThroughItsRowAndNeverSwiped() {
        core.onServerMessage(command(startRun(), JSONObject().put("action", "slider_up").put("element_id", "e2")))
        sched.drain()
        assertEquals(listOf("slide(Attach,true)"), exec.calls)
        assertEquals("DONE", result().getString("outcome"))
    }

    @Test
    fun theExactReasonOfARefusedInputIsReported() {
        exec.outcomes += listOf(Outcome.DONE, Outcome.REFUSED)
        exec.reason = "type_no_focus"
        val type = JSONObject().put("action", "type_text").put("element_id", "e0").put("text", "buy milk")
        core.onServerMessage(command(startRun(), type))
        sched.drain()
        assertEquals("type_no_focus", result().getString("reason_code"))
    }

    @Test
    fun aCommandIdRunsOnlyOnce() {
        val snap = startRun()
        val cmd = command(snap, tap("e2"))
        core.onServerMessage(cmd)
        sched.drain()
        val first = result().toString()
        core.onServerMessage(cmd)
        assertEquals(1, exec.calls.size)
        assertEquals(first, result().toString())
    }

    @Test
    fun aScreenStillOpeningIsLookedAtAgainBeforeTheResultIsSent() {
        val snap = startRun()
        core.onServerMessage(command(snap, JSONObject().put("action", "open_app").put("package", "com.android.settings")))
        screenNow = null
        sched.advance(900)
        assertTrue(sent.none { it.getString("type") == "action_result" })
        screenNow = chat
        sched.advance(600) // two looks that are alike
        assertFalse(result().isNull("screen"))
        assertEquals(1, sent.count { it.getString("type") == "action_result" })
    }

    @Test
    fun aScreenThatNeverOpensIsReportedAsMissing() {
        val snap = startRun()
        core.onServerMessage(command(snap, JSONObject().put("action", "open_app").put("package", "com.android.settings")))
        screenNow = null
        sched.advance(3_000)
        assertTrue(result().isNull("screen"))
    }

    @Test
    fun staleSnapshotIsRejectedWithoutTouchingTheScreen() {
        startRun()
        core.onServerMessage(command("some_older_snapshot", tap("e2")))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals("INVALID", result().getString("outcome"))
        assertEquals("stale_snapshot", result().getString("reason_code"))
    }

    /** Android's org.json gives the text "null" for a JSON null; the JVM library does not. */
    private class AndroidJson : JSONObject() {
        override fun optString(key: String): String = optString(key, "")

        override fun optString(key: String, defaultValue: String): String =
            if (has(key)) get(key).toString() else defaultValue
    }

    @Test
    fun nullFieldsFromTheServerAreNotReadAsTheWordNull() {
        val snap = startRun()
        val step = AndroidJson().put("action", "open_app").put("package", "com.android.settings")
            .put("element_id", JSONObject.NULL).put("text", JSONObject.NULL).put("label", JSONObject.NULL)
        core.onServerMessage(command(snap, step))
        sched.drain()
        assertEquals(listOf("app:com.android.settings"), launcher.opened)
        assertEquals("DONE", result().getString("outcome"))
    }

    @Test
    fun startingFromSaarthiGoesHomeFirstThenSendsTheScreen() {
        // Saarthi's own window is never captured, so a run started from its main screen sees nothing.
        screenNow = null
        exec.controllable = false
        assertTrue(core.start("turn on Wi-Fi", "en", false, "2026-12-19", 330))
        assertEquals(listOf("home"), exec.calls)
        assertTrue(sent.isEmpty())
        assertTrue(ui.events.isEmpty())
        screenNow = view("snap_home", "com.sec.android.app.launcher", el("e0", "Phone"))
        exec.controllable = true
        sched.advance(1_000)
        assertEquals("action_start", sent.single().getString("type"))
        assertEquals(listOf("home"), exec.calls)
    }

    @Test
    fun startFailsClosedWhenNoScreenAppears() {
        screenNow = null
        core.start("turn on Wi-Fi", "en", false, "2026-12-19", 330)
        sched.drain()
        assertTrue(sent.isEmpty())
        assertEquals(listOf("failed:no_screen"), ui.events)
        assertEquals(ActionRunCore.State.DONE, core.state)
    }

    @Test
    fun stopWhileLeavingSaarthiNeverStartsTheRun() {
        screenNow = null
        core.start("turn on Wi-Fi", "hi", false, "2026-12-19", 330)
        core.stop()
        screenNow = chat
        sched.drain()
        assertTrue(sent.isEmpty())
        assertEquals(listOf("stopped:रोक दिया।"), ui.events)
    }

    @Test
    fun aLostConnectionEndsTheRunAtOnceAndLaterRepliesDoNothing() {
        val snap = startRun()
        core.onLinkFailure("network")
        assertEquals(listOf("failed:link_network"), ui.events)
        core.onServerMessage(command(snap, tap("e2")))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals(1, ui.events.size)
    }

    @Test
    fun aLostConnectionAfterStopIsSilent() {
        startRun()
        core.stop()
        val before = ui.events.size
        core.onLinkFailure("network")
        assertEquals(before, ui.events.size)
    }

    @Test
    fun aSlowAnswerStillRunsWhenTheScreenHasNotChanged() {
        val snap = startRun()
        sched.advance(6_000)
        core.onServerMessage(command(snap, tap("e2")))
        sched.drain()
        assertEquals(listOf("tap(540,1056)"), exec.calls)
    }

    @Test
    fun aVerySlowAnswerNeverRuns() {
        val snap = startRun()
        sched.advance(31_000)
        core.onServerMessage(command(snap, tap("e2")))
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun aSlowAnswerIsStaleWhenTheScreenChangedMeanwhile() {
        val snap = startRun()
        screenNow = chat.copy(elements = chat.elements.filter { it.id != "e2" })
        sched.advance(6_000)
        core.onServerMessage(command(snap, tap("e2")))
        assertTrue(exec.calls.isEmpty())
        assertEquals("stale_snapshot", result().getString("reason_code"))
    }

    private fun food(hint: String, banner: String, field: Int = 1, pkg: String = "in.food") = view(
        "snap_food", pkg,
        el("e0", banner, role = "text", row = 0),
        el("e1", "Search for products", role = "other", row = field),
        el("e2", hint, role = "text", row = field),
        el("e3", "Send", role = "button", row = 3),
    )

    private fun slowTap(id: String, after: SnapshotView) {
        screenNow = food("Try 'Pizza'", "70% off")
        val snap = startRun()
        screenNow = after
        sched.advance(6_000)
        core.onServerMessage(command(snap, tap(id)))
        sched.drain()
    }

    private fun check(label: String, guided: Boolean = false) = LocalActionSafety.check(
        ActStep(StepAction.TAP, elementId = "e0"), view("s", "in.ride", el("e0", label, role = "button", row = 0)), guided,
    )

    @Test
    fun theLastButtonIsNeverPressedAndGuideWarns() {
        for (label in listOf("Book Bike", "Book ride", "Request ride", "Confirm booking", "Place order", "Book Uber Go car")) {
            assertEquals(label, LocalActionSafety.Verdict.Refuse("final_button"), check(label))
            assertEquals(label, LocalActionSafety.Verdict.Confirm("final_button"), check(label, guided = true))
        }
        assertEquals(LocalActionSafety.Verdict.Refuse("banned_label"), check("Pay ₹499", guided = true))
    }

    @Test
    fun otherConfirmButtonsAskAndOrdinaryOnesDoNot() {
        assertEquals(LocalActionSafety.Verdict.Confirm("label:confirm"), check("Confirm location"))
        for (label in listOf("Bookmarks", "Bike", "Your orders", "Facebook")) {
            assertEquals(label, LocalActionSafety.Verdict.Allow, check(label))
        }
    }

    @Test
    fun aMovingBannerDoesNotMakeASlowAnswerStale() {
        slowTap("e1", food("Try 'Pizza'", "Free delivery"))
        assertEquals("DONE", result().getString("outcome"))
    }

    @Test
    fun aSearchBoxIsFoundByAnyHint() {
        slowTap("e2", food("Try 'Biryani'", "Free delivery"))
        assertEquals("DONE", result().getString("outcome"))
    }

    @Test
    fun aTargetThatMovedOrAnotherAppIsStillStale() {
        slowTap("e1", food("Try 'Pizza'", "70% off", field = 2))
        assertEquals("stale_snapshot", result().getString("reason_code"))
    }

    @Test
    fun anotherAppIsStillStale() {
        slowTap("e1", food("Try 'Pizza'", "70% off", pkg = "in.other"))
        assertEquals("stale_snapshot", result().getString("reason_code"))
    }

    @Test
    fun aStepThatNeedsAYesStillWantsTheWholePageUnchanged() {
        slowTap("e3", food("Try 'Pizza'", "Free delivery"))
        assertEquals("stale_snapshot", result().getString("reason_code"))
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun chunkStopsWhenTheNextTargetIsGoneOnTheFreshScreen() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e2"), tap("e0")))
        // After the first tap the screen changes: the field is gone.
        screenNow = view("snap_attach", "com.whatsapp", el("e0", "Document", row = 0), el("e1", "Camera", row = 1))
        sched.drain()
        assertEquals(1, exec.calls.size)
        val r = result()
        assertEquals("DONE", r.getString("outcome"))
        assertEquals(1, r.getInt("executed"))
        assertEquals("chunk_revalidation_failed", r.getString("reason_code"))
    }

    @Test
    fun reidentifiesAMovedElementByLabelAndRole() {
        val snap = startRun()
        // Same screen, but a banner pushed every id down by one.
        screenNow = view(
            "snap_chat2", "com.whatsapp",
            el("e0", "New message from Amma", role = "text", row = 0, clickable = false),
            el("e1", "Type a message", role = "edit_text", row = 1),
            el("e2", "Send", role = "image_button", row = 2),
            el("e3", "Attach", role = "image_button", row = 3),
        )
        core.onServerMessage(command(snap, tap("e2")))
        sched.drain()
        assertEquals(listOf("tap(540,1296)"), exec.calls) // Attach's new row, not the old e2
    }

    @Test
    fun confirmDeniedNeverTaps() {
        val snap = startRun()
        prompter.answer = ConfirmAnswer.DENIED
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals("REFUSED", result().getString("outcome"))
        assertEquals("denied", result().getString("confirm"))
        assertEquals("Send", prompter.asked.single().label)
    }

    @Test
    fun confirmTimesOutClosed() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        sched.advance(ActionRunCore.CONFIRM_TIMEOUT_MS + 1)
        assertTrue(exec.calls.isEmpty())
        assertEquals("timeout", result().getString("confirm"))
        // A late "yes" after the timeout does nothing.
        prompter.last!!(ConfirmAnswer.APPROVED)
        sched.drain()
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun aConfirmCardThatCannotBeShownIsANo() {
        val snap = startRun()
        prompter.throwOnAsk = true
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals("denied", result().getString("confirm"))
    }

    @Test
    fun localVetoAsksEvenWhenTheServerDidNot() {
        val snap = startRun()
        prompter.answer = ConfirmAnswer.APPROVED
        // The server sent Send as a plain step (it should not): the phone still asks first,
        // and the chunk is cut to that one step.
        core.onServerMessage(command(snap, tap("e1"), tap("e2")))
        sched.drain()
        assertEquals(1, prompter.asked.size)
        assertEquals(listOf("tap(540,816)"), exec.calls)
        assertEquals(1, result().getInt("executed"))
    }

    @Test
    fun callButtonIsRefusedLocally() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e3")))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals("local_veto:call_button", result().getString("reason_code"))
    }

    @Test
    fun deniedAppIsRefusedLocally() {
        screenNow = view("snap_pay", "com.phonepe.app", el("e0", "Recharge"))
        val snap = startRun("recharge")
        core.onServerMessage(command(snap, tap("e0")))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals("local_veto:deny_package", result().getString("reason_code"))
    }

    @Test
    fun executorThatNeverAnswersIsUnknown() {
        val snap = startRun()
        exec.hold = true
        core.onServerMessage(command(snap, tap("e2")))
        sched.advance(ActionRunCore.STEP_TIMEOUT_MS + 1)
        assertEquals("UNKNOWN", result().getString("outcome"))
        assertEquals(1, exec.released)
        // The late callback is ignored: still one result.
        exec.pending.single()(Outcome.DONE)
        sched.drain()
        assertEquals(1, sent.count { it.getString("type") == "action_result" })
    }

    @Test
    fun stopSpeaksInTheUsersLanguageAndIgnoresLateResults() {
        val snap = startRun()
        exec.hold = true
        core.onServerMessage(command(snap, tap("e2"), tap("e0")))
        core.stop()
        assertEquals("stopped:நிறுத்திவிட்டேன்.", ui.events.last())
        assertEquals(1, exec.released)
        assertEquals(1, prompter.dismissed)
        assertEquals("STOP", sent.last().getString("command"))
        exec.pending.single()(Outcome.DONE)
        sched.drain()
        assertTrue(sent.none { it.getString("type") == "action_result" })
        assertEquals(1, exec.calls.size)
        assertEquals(ActionRunCore.State.STOPPED, core.state)
        // Further commands are ignored.
        core.onServerMessage(command(snap, tap("e2"), id = "run1.c2"))
        assertEquals(1, exec.calls.size)
    }

    @Test
    fun stopWhileConfirmingDismissesTheCard() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        core.stop()
        prompter.last!!(ConfirmAnswer.APPROVED)
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertTrue(prompter.dismissed >= 1)
    }

    @Test
    fun intentAndAppStepsUseTheLauncher() {
        val snap = startRun("add birthday")
        core.onServerMessage(
            command(
                snap,
                JSONObject().put("action", "open_intent").put("intent", JSONObject().put("kind", "OPEN_CALENDAR_EVENT")),
            ),
        )
        sched.drain()
        assertEquals(listOf("intent:OPEN_CALENDAR_EVENT"), launcher.opened)
        assertEquals("DONE", result().getString("outcome"))
    }

    @Test
    fun visionTapNeedsConsentAndASafePoint() {
        val snap = startRun(vision = false)
        val vision = JSONObject().put("action", "vision_tap").put("label", "the green play button")
        core.onServerMessage(command(snap, vision))
        sched.drain()
        assertEquals("vision_no_consent", result().getString("reason_code"))

        setUp()
        val snap2 = startRun(vision = true)
        grounded = 0.5f to 0.44f // row 2: a single enabled button
        core.onServerMessage(command(snap2, vision))
        sched.drain()
        assertEquals("DONE", result().getString("outcome"))
        assertEquals(listOf("tap(540,1056)"), exec.calls)

        for (y in listOf(0.24f, 0.85f)) {
            setUp()
            grounded = 0.5f to y
            core.onServerMessage(command(startRun(vision = true), vision))
            assertEquals("vision_unverified_button", result().getString("reason_code"))
            assertTrue(exec.calls.isEmpty())
        }

        setUp()
        val snap3 = startRun(vision = true)
        grounded = 0.5f to 0.995f // the navigation bar
        core.onServerMessage(command(snap3, vision))
        sched.drain()
        assertEquals("vision_point_outside_safe_area", result().getString("reason_code"))
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun visionTapThatFindsNothingOrAnotherScreenIsNotARefusal() {
        val vision = JSONObject().put("action", "vision_tap").put("label", "the green play button")
        core.onServerMessage(command(startRun(vision = true), vision))
        sched.drain()
        assertEquals("INVALID", result().getString("outcome"))
        assertEquals("vision_not_grounded", result().getString("reason_code"))

        setUp()
        val snap = startRun(vision = true)
        grounded = 0.5f to 0.24f
        changeScreenWhileLooking = true
        core.onServerMessage(command(snap, vision))
        sched.drain()
        assertEquals("vision_screen_changed", result().getString("reason_code"))
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun visionNeverTapsAButtonThatNeedsAYes() {
        val snap = startRun(vision = true)
        grounded = 0.5f to 0.34f // row 1: Send
        core.onServerMessage(command(snap, JSONObject().put("action", "vision_tap").put("label", "the green arrow")))
        sched.drain()
        assertEquals("vision_needs_confirm", result().getString("reason_code"))
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun doneSteerAndTeachBack() {
        val snap = startRun()
        val before = sent.size
        core.steer("use the paperclip") // no run id yet: nothing to steer
        assertEquals(before, sent.size)
        core.onServerMessage(command(snap, tap("e2")))
        sched.drain()
        core.steer("use the paperclip")
        assertEquals("STEER", sent.last().getString("command"))
        core.onServerMessage(
            JSONObject().put("type", "action_done").put("run_id", "run1").put("outcome", "done")
                .put("speech_text", "முடிந்தது").put("teach_back_available", true),
        )
        assertEquals("done:done", ui.events.last())
        core.requestTeachBack()
        assertEquals("TEACH_BACK", sent.last().getString("command"))
        core.onServerMessage(
            JSONObject().put("type", "action_teach_back").put("run_id", "run1")
                .put("steps", JSONArray().put(JSONObject().put("label", "Attach"))),
        )
        assertEquals(1, replays.size)
        assertEquals(1, exec.calls.size) // teach-back never taps
    }

    @Test
    fun aSlowServerIsAnnouncedOnceBeforeTheRunFails() {
        startRun()
        sched.advance(ActionRunCore.WAITING_MS - 1)
        assertEquals(0, ui.events.count { it == "waiting" })
        sched.advance(2)
        sched.advance(5_000)
        assertEquals(1, ui.events.count { it == "waiting" })
    }

    @Test
    fun onlyTheAppTheRequestNamesIsSent() {
        core.start("Open Gmail", "en", false, null, null) { FoundApp("com.google.android.gm", "Gmail") }
        val app = sent.last().getJSONObject("app")
        assertEquals("com.google.android.gm", app.getString("package"))
        assertEquals("Gmail", app.getString("name"))
        assertEquals(2, app.length())
    }

    @Test
    fun oneMomentIsShownFirstAndSpokenLaterOncePerWait() {
        val snap = startRun()
        sched.advance(3_000)
        core.onServerMessage(command(snap, tap("e0")))
        sched.advance(ActionRunCore.WAITING_MS - 1_000) // the first wait's timers find another wait
        assertEquals(0, ui.events.count { it == "waiting" })
        assertEquals(ActionRunCore.State.AWAITING_SERVER, core.state)
        sched.advance(3_000)
        assertEquals(1, ui.events.count { it == "waiting" })
        assertEquals(0, ui.events.count { it == "still_waiting" })
        sched.advance(10_000)
        assertEquals(1, ui.events.count { it == "still_waiting" })
    }

    @Test
    fun serverSilenceEndsTheRun() {
        startRun()
        sched.advance(ActionRunCore.SERVER_TIMEOUT_MS + 1)
        assertEquals("failed:server_timeout", ui.events.last())
        assertFalse(core.state == ActionRunCore.State.AWAITING_SERVER)
    }

    @Test
    fun malformedOrCoordinateCommandsAreIgnored() {
        val snap = startRun()
        core.onServerMessage(command(snap, JSONObject().put("action", "tap").put("x", 10).put("y", 20)))
        core.onServerMessage(JSONObject().put("type", "action_step").put("run_id", "run1"))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertTrue(sent.none { it.getString("type") == "action_result" })
    }

    @Test
    fun confirmDetailsReachTheCard() {
        val snap = startRun()
        val details = JSONObject().put("kind", "send").put("app", "WhatsApp").put("to", "Ravi")
            .put("body", "good morning").put("when", JSONObject.NULL)
        core.onServerMessage(command(snap, tap("e1"), confirm = true).put("details", details))
        sched.drain()
        val shown = prompter.asked.single().details!!
        assertEquals(ConfirmDetails.Kind.SEND, shown.kind)
        assertEquals("good morning", shown.body)
        assertEquals(null, shown.time)
    }

    @Test
    fun unknownConfirmDetailsFallBackToTheSpokenQuestion() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e1"), confirm = true).put("details", JSONObject().put("kind", "other")))
        sched.drain()
        assertEquals(null, prompter.asked.single().details)
    }

    @Test
    fun theUiHearsOnlyAYes() {
        val snap = startRun()
        prompter.answer = ConfirmAnswer.APPROVED
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        sched.drain()
        assertTrue("confirmed" in ui.events)
    }

    @Test
    fun aNoIsNotShownAsConfirmed() {
        val snap = startRun()
        prompter.answer = ConfirmAnswer.DENIED
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        sched.drain()
        assertFalse("confirmed" in ui.events)
    }

    @Test
    fun abandonEndsTheRunWithoutAWord() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        val before = ui.events.toList()
        core.abandon()
        assertEquals("STOP", sent.last().getString("command"))
        prompter.last!!(ConfirmAnswer.APPROVED)
        sched.advance(ActionRunCore.SERVER_TIMEOUT_MS + 1)
        assertTrue(exec.calls.isEmpty())
        assertEquals(before, ui.events)
    }

    /** The user opens Saarthi in the middle of a run to say something else: no card may cover the page. */
    @Test
    fun openingSaarthiEndsTheRunWithoutAQuestion() {
        val snap = startRun()
        exec.inSaarthi = true
        core.onServerMessage(command(snap, tap("e2")))
        sched.drain()
        assertEquals("STOP", sent.last().getString("command"))
        assertTrue(exec.calls.isEmpty())
        assertTrue(ui.events.last().startsWith("stopped"))
        assertTrue(ui.events.none { it.startsWith("done") || it.startsWith("failed") })
    }

    // --- a page that is opened straight from Saarthi ---------------------------------------

    private val settingsPage = JSONObject().put("action", "open_intent")
        .put("intent", JSONObject().put("kind", "OPEN_SETTINGS").put("action", "android.settings.BLUETOOTH_SETTINGS"))

    private fun startInSaarthi(guided: Boolean): String {
        core = newCore(opensFirst = true, guided = guided)
        exec.inSaarthi = true
        exec.controllable = false
        screenNow = null
        val snap = startRun("turn on bluetooth")
        assertEquals("nothing of Saarthi's own page is sent", 0, sent.last().getJSONObject("screen").getJSONArray("elements").length())
        return snap
    }

    private fun anotherAppIsInFront() {
        exec.inSaarthi = false
        exec.controllable = true
        screenNow = chat
    }

    @Test
    fun aPageIsOpenedAtOnceFromSaarthiAndThenRead() {
        for (guided in listOf(true, false)) {
            setUp()
            val snap = startInSaarthi(guided)
            core.onServerMessage(command(snap, settingsPage))
            assertEquals(listOf("intent:OPEN_SETTINGS"), launcher.opened)
            anotherAppIsInFront()
            sched.advance(4_000)
            assertEquals("DONE", result().getString("outcome"))
            assertEquals("com.whatsapp", result().getJSONObject("screen").getString("package"))
            assertTrue("nothing was pressed", exec.calls.none { it.startsWith("tap") })
        }
    }

    @Test
    fun onlyAnIntentMayFollowAScreenThatWasNotRead() {
        val snap = startInSaarthi(false)
        core.onServerMessage(command(snap, JSONObject().put("action", "back")))
        assertTrue(launcher.opened.isEmpty())
        assertTrue(exec.calls.none { it == "back" })
        anotherAppIsInFront()
        sched.advance(4_000)
        assertEquals("REFUSED", result().getString("outcome"))
        assertTrue(exec.calls.none { it == "back" })
    }

    /** Without this a guided run waited for ever in Saarthi, and an action run stopped without a word. */
    @Test
    fun aPageThatDoesNotOpenIsToldAndNeverWaitedForForEver() {
        for (guided in listOf(true, false)) {
            setUp()
            launcher.ok = false
            val snap = startInSaarthi(guided)
            core.onServerMessage(command(snap, settingsPage))
            anotherAppIsInFront()
            sched.advance(4_000)
            assertEquals("REFUSED", result().getString("outcome"))

            setUp()
            launcher.ok = false
            val again = startInSaarthi(guided)
            core.onServerMessage(command(again, settingsPage))
            sched.advance(30_000)
            assertTrue("still in Saarthi: ends", ui.events.last().startsWith("failed"))
        }
    }

    @Test
    fun stopBeforeTheOpenedPageIsReadSendsNoResult() {
        val snap = startInSaarthi(false)
        core.onServerMessage(command(snap, settingsPage))
        core.stop()
        anotherAppIsInFront()
        sched.advance(10_000)
        assertTrue(sent.none { it.getString("type") == "action_result" })
        assertEquals(1, launcher.opened.size)
    }

    // --- a question of Android ("Allow location?") ----------------------------------------

    @Test
    fun aQuestionOfAndroidIsLeftToTheUserAndTheRunGoesOnAfterIt() {
        core.onServerMessage(command(startRun(), tap("e2")))
        exec.androidAsks = true
        sched.advance(20_000)
        assertEquals("nothing is pressed for the user", 1, exec.calls.size)
        assertEquals(1, ui.events.count { it == "user_answers" })
        assertTrue("no result until it is answered", sent.none { it.getString("type") == "action_result" })
        exec.androidAsks = false
        sched.advance(3_000)
        assertEquals("DONE", result().getString("outcome"))
        assertTrue(result().getLong("paused_ms") >= 19_000)
        assertEquals("com.whatsapp", result().getJSONObject("screen").getString("package"))
    }

    @Test
    fun aQuestionThatComesLateHoldsTheNextStep() {
        val snap = startRun()
        exec.androidAsks = true
        core.onServerMessage(command(snap, tap("e2")))
        sched.advance(5_000)
        assertTrue(exec.calls.isEmpty())
        exec.androidAsks = false
        sched.advance(5_000)
        assertEquals("DONE", result().getString("outcome"))
        assertEquals(1, exec.calls.size)
    }

    @Test
    fun aQuestionThatNobodyAnswersEndsTheStepAndNothingIsPressed() {
        val snap = startRun()
        exec.androidAsks = true
        core.onServerMessage(command(snap, tap("e2")))
        sched.advance(ActionRunCore.ANSWER_LIMIT_MS + 2_000)
        assertEquals("cannot_control", result().getString("reason_code"))
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun stopWorksWhileAndroidAsks() {
        val snap = startRun()
        exec.androidAsks = true
        core.onServerMessage(command(snap, tap("e2")))
        sched.advance(1_000)
        core.stop()
        exec.androidAsks = false
        sched.advance(10_000)
        assertTrue(exec.calls.isEmpty())
        assertEquals(ActionRunCore.State.STOPPED, core.state)
    }

    @Test
    fun aGoogleDialogThatSwitchesLocationOnIsAskedAboutByThePhoneItself() {
        screenNow = view("loc", "com.google.android.gms", el("e0", "No thanks"), el("e1", "Turn on", row = 1))
        core.onServerMessage(command(startRun("take me to the airport"), tap("e1")))
        sched.advance(1_000)
        assertTrue("the server forgot to ask; the phone asks", exec.calls.isEmpty())
        assertEquals(ActionRunCore.State.CONFIRMING, core.state)
    }

    @Test
    fun aNotificationOverTheTargetIsWaitedFor() {
        val snap = startRun()
        exec.covered = true
        core.onServerMessage(command(snap, tap("e2")))
        sched.advance(4_000)
        assertTrue(exec.calls.isEmpty())
        exec.covered = false
        sched.advance(3_000)
        assertEquals(1, exec.calls.size)
        assertEquals("DONE", result().getString("outcome"))
    }

    @Test
    fun aTargetThatStaysCoveredIsNotTapped() {
        val snap = startRun()
        exec.covered = true
        core.onServerMessage(command(snap, tap("e2")))
        sched.advance(ActionRunCore.COVER_LIMIT_MS + 1_000)
        assertTrue(exec.calls.isEmpty())
        assertEquals("target_covered", result().getString("reason_code"))
    }

    @Test
    fun aPageThatOpensLateIsReadWhenItIsThere() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e2")))
        sched.advance(1_000)
        screenNow = view("n", "com.whatsapp", el("e0", "Next page"), el("e1", "More", row = 1))
        sched.advance(1_500)
        val seen = result().getJSONObject("screen").getJSONArray("elements").getJSONObject(0).getString("text")
        assertEquals("Next page", seen)
    }

    @Test
    fun privatePageNeverEntersTheDecisionLink() {
        screenNow = chat.copy(sensitive = true)
        core.start("Open settings", "en", false, null, null)
        sched.advance(5_000)
        assertTrue(sent.isEmpty())
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun stopDuringFirstDecisionDiscardsItsReply() {
        val snap = startRun()
        core.stop()
        core.onServerMessage(command(snap, tap("e2")))
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals(ActionRunCore.State.STOPPED, core.state)
    }

    @Test
    fun noIsTerminalEvenIfAnotherCommandArrives() {
        val snap = startRun()
        prompter.answer = ConfirmAnswer.DENIED
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        core.onServerMessage(command(snap, tap("e2"), id = "run1.c2"))
        sched.drain()
        assertEquals(ActionRunCore.State.STOPPED, core.state)
        assertTrue(exec.calls.isEmpty())
    }

    @Test
    fun disconnectDuringConfirmationRejectsLateApproval() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e1"), confirm = true))
        core.onLinkFailure("network")
        prompter.last!!(ConfirmAnswer.APPROVED)
        sched.drain()
        assertTrue(exec.calls.isEmpty())
        assertEquals(ActionRunCore.State.DONE, core.state)
    }

    @Test
    fun noLateTypingAfterStopTimeoutOrDisconnect() {
        for (cancel in listOf("stop", "loss", "timeout")) {
            setUp()
            val snap = startRun()
            exec.hold = true
            val type = JSONObject().put("action", "type_text").put("element_id", "e0").put("text", "sample")
            core.onServerMessage(command(snap, type))
            when (cancel) {
                "stop" -> core.stop()
                "loss" -> core.onLinkFailure("network")
                else -> sched.advance(ActionRunCore.STEP_TIMEOUT_MS + 1)
            }
            exec.pending.single()(Outcome.DONE)
            sched.drain()
            assertEquals(cancel, 1, exec.calls.size)
        }
    }

    @Test
    fun lateGroundingCannotTapAfterRestartOrTimeout() {
        for (restart in listOf(true, false)) {
            setUp()
            deferGround = true
            val snap = startRun(vision = true)
            core.onServerMessage(command(snap, JSONObject().put("action", "vision_tap").put("label", "icon")))
            if (restart) {
                core.stop()
                startRun()
            } else {
                sched.advance(ActionRunCore.VISION_STEP_TIMEOUT_MS + 1)
            }
            answerGround!!(0.5f to 0.24f)
            sched.drain()
            assertTrue(exec.calls.isEmpty())
        }
    }

    @Test
    fun stopBetweenStepsDropsTheScheduledPress() {
        val snap = startRun()
        core.onServerMessage(command(snap, tap("e2"), tap("e0")))
        core.stop()
        sched.drain()
        assertEquals(1, exec.calls.size)
    }

    @Test
    fun aLostConnectionHasItsOwnWords() {
        assertTrue(ai.saarthi.action.core.ConnectionWords.isConnection("link_network"))
        assertFalse(ai.saarthi.action.core.ConnectionWords.isConnection("no_screen"))
        val words = ai.saarthi.action.core.ConnectionWords
        assertEquals(7, words.LOST.size)
        assertEquals(words.LOST.keys, words.HELPER.keys)
        assertEquals(words.LOST, words.lines("link_network"))
        for (code in listOf("link_http_401", "link_http_503", "link_no_session", "link_bad_reply", "server_timeout")) {
            assertEquals("the internet is not blamed for $code", words.HELPER, words.lines(code))
        }
    }

    @Test
    fun aBarePlaceIsNeverPressedInActionMode() {
        val snap = startRun(vision = true)
        val step = JSONObject().put("action", "vision_tap").put("label", "the marked place")
            .put("point_norm", org.json.JSONArray(listOf(0.5, 0.24)))
        core.onServerMessage(command(snap, step))
        sched.drain()
        assertEquals("point_only_in_guide", result().getString("reason_code"))
        assertTrue(exec.calls.isEmpty())
    }
}
