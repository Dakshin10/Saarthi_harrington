package ai.saarthi.action

import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.ActionRunCore
import ai.saarthi.action.core.Aim
import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.GuideExecutor
import ai.saarthi.action.core.GuideLauncher
import ai.saarthi.action.core.GuidePointer
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.StepAction
import ai.saarthi.mode.UserEvent
import ai.saarthi.resolve.ClickAttributor.ClickSource
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Guide mode on the action loop: Saarthi points and waits, the user does every step. */
class GuideExecutorTest {
    private lateinit var hands: FakeActionExecutor
    private lateinit var sched: ManualScheduler
    private lateinit var ui: RecordingUi
    private lateinit var prompter: ScriptedPrompter
    private lateinit var launcher: RecordingLauncher
    private lateinit var guide: GuideExecutor
    private lateinit var core: ActionRunCore
    private val pointed = mutableListOf<String>()
    private val sent = mutableListOf<JSONObject>()
    private var screenNow: SnapshotView? = null
    private var captures = 0
    private var seq = 0

    private val page = view(
        "page", "com.android.settings",
        el("e0", "Bluetooth", row = 0), el("e1", "Wi-Fi", row = 1), el("e2", "Search", role = "edit_text", row = 2),
        el("e3", "Send", row = 3), el("e4", "Display", row = 4), el("e5", "Sound", row = 5),
    )
    private val next = view("next", "com.android.settings", el("e0", "Paired devices"), el("e1", "Pair new device", row = 1))
    private val home = view("home", "com.sec.android.app.launcher", el("e0", "Phone"), el("e1", "Camera", row = 1))

    private val pointer = object : GuidePointer {
        override fun ring(aim: Aim) {
            pointed += "ring:${aim.element?.label}${if (aim.warning) ":warning" else ""}"
        }

        override fun clear() {
            pointed += "clear"
        }

        override fun hint() {
            pointed += "hint"
        }
    }

    @Before
    fun setUp() {
        hands = FakeActionExecutor()
        sched = ManualScheduler()
        ui = RecordingUi()
        prompter = ScriptedPrompter()
        launcher = RecordingLauncher()
        sent.clear()
        pointed.clear()
        screenNow = page
        val capture = {
            captures++
            screenNow?.let { it.copy(snapshotId = "${it.snapshotId}#$captures", capturedAtMs = sched.now) }
        }
        guide = GuideExecutor(hands, capture, pointer, sched)
        core = ActionRunCore(
            executor = guide, screen = capture, link = { sent += it }, prompter = prompter, ui = ui,
            launcher = GuideLauncher(launcher), scheduler = sched, nextSeq = { ++seq }, guided = true,
        )
    }

    private fun begin(): String {
        assertTrue(core.start("turn on bluetooth", "en", false, "2026-12-25", 330))
        return sent.last().getJSONObject("screen").getString("snapshot_id")
    }

    private fun command(snap: String, vararg steps: JSONObject, id: String = "c1", type: String = "action_step") =
        core.onServerMessage(
            JSONObject().put("type", type).put("run_id", "r").put("command_id", id).put("snapshot_id", snap)
                .put("rung", "tree").put("steps", JSONArray(steps.toList())).put("requires_confirm", false)
                .put("speech_text", "Tap it").put("caption_text", "Tap it"),
        )

    private fun step(action: String, id: String? = null) = JSONObject().put("action", action).apply { id?.let { put("element_id", it) } }

    private fun click(label: String, row: Int) = guide.onUserEvent(
        UserEvent.Clicked(ClickSource(null, listOf(label), listOf(0.1f, 0.2f + 0.1f * row, 0.9f, 0.28f + 0.1f * row), true)),
    )

    private fun results() = sent.filter { it.getString("type") == "action_result" }

    @Test
    fun theStartMessageSaysGuide() {
        begin()
        assertEquals("guide", sent.first().getString("mode"))
    }

    @Test
    fun noStepEverSendsAnyInput() {
        val steps = listOf(
            step("tap", "e0"), step("long_press", "e0"), step("type_text", "e2").put("text", "hello"),
            step("scroll_down"), step("scroll_up"), step("back"), step("home"), step("wait"),
        )
        for ((i, s) in steps.withIndex()) {
            screenNow = page
            setUp()
            command(begin(), s, id = "c$i")
            sched.advance(60_000)
            screenNow = next
            sched.advance(60_000)
            core.stop()
        }
        for (key in ActionKey.entries) guide.key(key) { }
        assertEquals(emptyList<String>(), hands.calls)
    }

    @Test
    fun homeIsPressedOnlyToLeaveSaarthiAtTheStart() {
        hands.controllable = false
        core.start("turn on bluetooth", "en", false, null, null)
        assertEquals(listOf("home"), hands.calls)
    }

    @Test
    fun theRightTapEndsTheStep() {
        command(begin(), step("tap", "e0"))
        assertTrue("ring:Bluetooth" in pointed)
        assertTrue(results().isEmpty())
        click("Bluetooth", 0)
        screenNow = next
        sched.advance(3_000)
        assertEquals("DONE", results().single().getString("outcome"))
        assertEquals("clear", pointed.last())
    }

    @Test
    fun aSlowUserIsWaitedForWithoutLimitAndReminded() {
        command(begin(), step("tap", "e0"))
        sched.advance(10 * 60_000)
        assertTrue(results().isEmpty())
        assertEquals(30, pointed.count { it == "hint" })
        click("Bluetooth", 0)
        sched.advance(3_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun aWrongTapIsReportedWithTheNewScreenAndDoesNotEndTheRun() {
        command(begin(), step("tap", "e0"))
        click("Display", 4)
        screenNow = next
        sched.advance(3_000)
        val r = results().single()
        assertEquals("INVALID", r.getString("outcome"))
        assertEquals("user_tapped_other", r.getString("reason_code"))
        assertEquals(0, r.getInt("executed"))
        assertTrue(r.getJSONObject("screen").getString("snapshot_id").startsWith("next"))
        assertEquals(ActionRunCore.State.AWAITING_SERVER, core.state)
    }

    @Test
    fun aTapWithoutAClickEventCountsWhenTheScreenReallyChanged() {
        command(begin(), step("tap", "e0"))
        screenNow = next
        sched.advance(6_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun aSwitchThatTurnedOnWithoutAClickEventCounts() {
        fun page(on: Boolean) = view("s", "com.android.settings", el("e0", "Bluetooth", role = "switch").copy(checked = on))
        screenNow = page(false)
        command(begin(), step("tap", "e0"))
        screenNow = page(true)
        sched.advance(6_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun theRingFollowsItsControlWhenThePageMoves() {
        command(begin(), step("tap", "e0"))
        val moved = listOf(0.1f, 0.24f, 0.9f, 0.32f)
        screenNow = page.copy(elements = page.elements.map { if (it.id == "e0") it.copy(boundsNorm = moved) else it })
        sched.advance(5_000)
        assertEquals(2, pointed.count { it == "ring:Bluetooth" })
        assertTrue(results().isEmpty())
    }

    @Test
    fun aNewLineElsewhereOnThePageIsNotATap() {
        command(begin(), step("tap", "e0"))
        screenNow = page.copy(elements = page.elements + el("e6", "12:01", role = "text", row = 6))
        sched.advance(30_000)
        assertTrue(results().isEmpty())
    }

    @Test
    fun goingHomeOrScrollingTheTargetAwayIsNotATap() {
        command(begin(), step("tap", "e0"))
        screenNow = home
        sched.advance(6_000)
        assertEquals("user_tapped_other", results().single().getString("reason_code"))

        setUp()
        command(begin(), step("tap", "e0"))
        guide.onUserEvent(UserEvent.Scrolled)
        screenNow = next
        sched.advance(6_000)
        assertEquals("INVALID", results().single().getString("outcome"))
    }

    @Test
    fun aClickReportedByAPartOfTheControlIsTheRightTap() {
        command(begin(), step("tap", "e0"))
        guide.onUserEvent(UserEvent.Clicked(ClickSource(null, listOf("other words"), listOf(0.4f, 0.199f, 0.6f, 0.281f), true)))
        sched.advance(3_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun aSwitchThatChangedCountsEvenWhenThePageScrolled() {
        fun page(on: Boolean) = view("s", "com.android.settings", el("e0", "Light", role = "switch").copy(checked = on))
        screenNow = page(false)
        command(begin(), step("tap", "e0"))
        guide.onUserEvent(UserEvent.Scrolled)
        screenNow = page(true)
        sched.advance(6_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun aPhoneCallInFrontIsNotATap() {
        command(begin(), step("tap", "e0"))
        screenNow = view("call", "com.samsung.android.incallui", el("e0", "Incoming call"))
        sched.advance(6_000)
        assertEquals("user_tapped_other", results().single().getString("reason_code"))
    }

    @Test
    fun scrollingToTheTargetFirstDoesNotSpoilTheTap() {
        command(begin(), step("tap", "e0"))
        guide.onUserEvent(UserEvent.Scrolled)
        sched.advance(3_000)
        screenNow = next
        sched.advance(6_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun noHintIsSpokenOverTheLockScreen() {
        command(begin(), step("tap", "e0"))
        hands.controllable = false
        sched.advance(120_000)
        assertEquals(0, pointed.count { it == "hint" })
    }

    @Test
    fun typingWaitsUntilTheFieldHoldsTheWords() {
        command(begin(), step("type_text", "e2").put("text", "Old songs"))
        assertTrue("ring:Search" in pointed)
        click("Search", 2)
        guide.onUserEvent(UserEvent.Typed("old"))
        sched.advance(30_000)
        assertTrue(results().isEmpty())
        guide.onUserEvent(UserEvent.Typed("old  songs "))
        sched.advance(3_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun scrollingWaitsUntilTheScreenMoves() {
        command(begin(), step("scroll_down"))
        sched.advance(30_000)
        assertTrue(results().isEmpty())
        guide.onUserEvent(UserEvent.Scrolled)
        screenNow = next
        sched.advance(4_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun onlyTheFirstStepOfAChunkIsAsked() {
        command(begin(), step("tap", "e0"), step("tap", "e1"))
        click("Bluetooth", 0)
        sched.advance(5_000)
        assertEquals(1, results().single().getInt("executed"))
        assertFalse(pointed.any { it.startsWith("ring:Wi-Fi") })
    }

    @Test
    fun sendIsRingedAsAWarningAndNoCardIsShown() {
        command(begin(), step("tap", "e3"))
        assertTrue("ring:Send:warning" in pointed)
        sched.advance(60_000)
        assertTrue(prompter.asked.isEmpty())
        assertTrue(results().isEmpty())
        prompter.answer = ConfirmAnswer.DENIED
        setUp()
        command(begin(), step("tap", "e3"), type = "confirm_action")
        assertTrue("ring:Send:warning" in pointed)
    }

    @Test
    fun paymentAndSecretControlsAreStillRefused() {
        screenNow = view("pay", "com.example.shop", el("e0", "Pay now"), el("e1", "Password", role = "edit_text", row = 1))
        command(begin(), step("tap", "e0"))
        assertEquals("REFUSED", results().last().getString("outcome"))
        setUp()
        screenNow = view("pay", "com.example.shop", el("e0", "Pay now"), el("e1", "Password", role = "edit_text", row = 1))
        command(begin(), step("type_text", "e1").put("text", "x"))
        assertEquals("REFUSED", results().last().getString("outcome"))
        assertFalse(pointed.any { it.startsWith("ring") })
    }

    @Test
    fun aLockedPhoneIsWaitedFor() {
        val snap = begin()
        hands.controllable = false
        command(snap, step("tap", "e0"))
        sched.advance(120_000)
        assertTrue(results().isEmpty())
        hands.controllable = true
        sched.advance(3_000)
        assertTrue("ring:Bluetooth" in pointed)
    }

    @Test
    fun onlyAppsAndSettingsPagesAreOpenedForTheUser() {
        val l = GuideLauncher(launcher)
        for (kind in listOf("SET_ALARM", "SET_TIMER", "SEND_TEXT", "OPEN_CALENDAR_EVENT", "DIAL", "SEARCH")) {
            assertFalse(kind, l.openIntent(mapOf("kind" to kind)))
        }
        assertTrue(l.openIntent(mapOf("kind" to "OPEN_SETTINGS")))
        assertTrue(l.openApp("com.android.settings"))
        assertEquals(listOf("intent:OPEN_SETTINGS", "app:com.android.settings"), launcher.opened)
    }

    @Test
    fun stopEndsTheWaitAndRemovesTheRing() {
        command(begin(), step("tap", "e0"))
        core.stop()
        click("Bluetooth", 0)
        sched.advance(60_000)
        assertTrue(results().isEmpty())
        assertEquals("clear", pointed.last())
        assertEquals(0, pointed.count { it == "hint" })
    }

    @Test
    fun anAimCarriesTheControlNotOnlyItsMiddle() {
        guide.aim(Aim(StepAction.TAP, page.elements[0], page))
        guide.tap(1f, 1f) { assertEquals(Outcome.DONE, it) }
        assertEquals("ring:Bluetooth", pointed.last())
    }
}
