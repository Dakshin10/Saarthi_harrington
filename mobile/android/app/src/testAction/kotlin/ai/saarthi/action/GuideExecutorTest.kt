package ai.saarthi.action

import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.ActionRunCore
import ai.saarthi.action.core.Aim
import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.GuideExecutor
import ai.saarthi.action.core.GuideLauncher
import ai.saarthi.action.core.GuidePointer
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.ScrollRoom
import ai.saarthi.action.core.Scroller
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.StepAction
import ai.saarthi.action.core.TorchWatch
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
    private var place: List<Float>? = null
    private lateinit var torch: FakeTorch
    private var screenNow: SnapshotView? = null

    private class FakeTorch : TorchWatch {
        var on: Boolean? = false
        var tile: List<Float>? = null
        var watching = false

        override fun begin() {
            watching = true
        }

        override fun isOn() = on

        override fun button() = tile

        override fun end() {
            watching = false
        }
    }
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
            place = aim.element?.boundsNorm
            pointed += "ring:${aim.element?.label}${if (aim.warning) ":warning" else ""}"
        }

        override fun clear() {
            pointed += "clear"
        }

        override fun hint() {
            pointed += "hint"
        }

        override fun stuck() {
            pointed += "stuck"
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
        torch = FakeTorch()
        guide = GuideExecutor(hands, capture, pointer, sched, torch)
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
            step("slider_up", "e0"), torchStep(true),
        )
        for ((i, s) in steps.withIndex()) {
            screenNow = page
            setUp()
            hands.slider = 0.5f
            command(begin(), s, id = "c$i")
            sched.advance(60_000)
            screenNow = next
            sched.advance(60_000)
            core.stop()
        }
        for (key in ActionKey.entries) guide.key(key) { }
        assertEquals(emptyList<String>(), hands.calls)
    }

    private fun torchStep(on: Boolean) = step("open_intent").put("intent", JSONObject().put("kind", "WAIT_TORCH").put("on", on))

    private fun ended() = results().last().run { getString("outcome") to optString("reason_code") }

    @Test
    fun theUserSlidesAndTheSliderItselfIsTheProof() {
        hands.slider = 0.4f
        command(begin(), step("slider_up", "e4"))
        assertTrue("ring:Display" in pointed)
        for (value in listOf(0.42f, 0.42f, 0.2f, 0.2f, 0.5f)) { // a drift, the wrong way, still moving
            hands.slider = value
            sched.advance(1_000)
        }
        assertTrue(results().isEmpty())
        sched.advance(4_000)
        assertEquals("DONE", ended().first)
        assertEquals(emptyList<String>(), hands.calls)
    }

    @Test
    fun aSliderAtItsEndOrOnAPageThatWasLeftIsNotDone() {
        hands.slider = 1f
        command(begin(), step("slider_up", "e4"))
        assertEquals("REFUSED" to "slider_at_end", ended())
        setUp()
        hands.slider = 0.4f
        command(begin(), step("slider_up", "e4"))
        hands.slider = null
        screenNow = next
        sched.advance(5_000)
        assertEquals("INVALID" to "user_tapped_other", ended())
    }

    @Test
    fun theTorchStepShowsTheCornerThenTheButtonAndEndsWhenTheTorchIsLit() {
        command(begin(), torchStep(true))
        assertEquals(TorchWatch.CORNER, place)
        val tile = listOf(0.1f, 0.3f, 0.2f, 0.4f)
        torch.tile = tile
        sched.advance(2_000)
        assertEquals(tile, place)
        assertEquals("ringed once, not at every look", 2, pointed.count { it.startsWith("ring") })
        assertTrue(results().isEmpty())
        torch.on = true
        sched.advance(4_000)
        assertEquals("DONE", ended().first)
        assertFalse(torch.watching)
        assertEquals(emptyList<String>(), hands.calls + launcher.opened)
    }

    @Test
    fun theTorchRingLeavesWhileTheUserIsBackInSaarthi() {
        command(begin(), torchStep(true))
        assertEquals(TorchWatch.CORNER, place)
        hands.inSaarthi = true
        sched.advance(2_000)
        assertFalse("nothing over Saarthi's own page", pointed.last().startsWith("ring"))
        hands.inSaarthi = false
        sched.advance(2_000)
        assertEquals(TorchWatch.CORNER, place)
        assertTrue(pointed.last().startsWith("ring"))
    }

    @Test
    fun stopEndsTheTorchWatch() {
        command(begin(), torchStep(false))
        torch.on = null
        sched.advance(5_000)
        assertTrue(torch.watching && results().isEmpty())
        core.stop()
        assertFalse(torch.watching)
    }

    @Test
    fun theTorchButtonIsKnownByItsName() {
        for (name in listOf("Torch", "Torch, Off, Button", "Flashlight on", "டார்ச்")) assertTrue(name, TorchWatch.names(name))
        for (name in listOf(null, "", "Torchlight cinema", "Wi-Fi, torch")) assertFalse(TorchWatch.names(name))
    }

    @Test
    fun aPageThatCannotScrollIsReportedAtOnce() {
        hands.scrollable = false
        command(begin(), step("scroll_up"))
        assertEquals("INVALID" to "cannot_scroll", ended())
    }

    @Test
    fun onlyListsThatGoUpAndDownCount() {
        val top = Scroller("androidx.recyclerview.widget.RecyclerView", up = false, down = true)
        val pages = Scroller("androidx.viewpager.widget.ViewPager", up = true, down = true)
        assertFalse(ScrollRoom.has(listOf(pages, top), down = false))
        assertTrue(ScrollRoom.has(listOf(pages, top), down = true))
        assertTrue("no list known: it can only be tried", ScrollRoom.has(listOf(pages), down = false))
        assertTrue(ScrollRoom.known(listOf(pages, top), down = true))
        assertFalse("nothing says that there is more", ScrollRoom.known(listOf(pages), down = true))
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
        // One reminder and one offer of another way, then wait quietly.
        assertEquals(1, pointed.count { it == "stuck" })
        assertEquals(1, pointed.count { it == "hint" })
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
    fun aCheckboxInsideTheRequestedRowCanProveItsTap() {
        fun settings(on: Boolean) = view(
            "s", "com.android.settings", el("e0", "Do not disturb"),
            el("e1", "State", role = "checkbox").copy(checked = on, clickableAncestorId = "e0"),
        )
        screenNow = settings(false)
        command(begin(), step("tap", "e0"))
        screenNow = settings(true)
        sched.advance(3_000)
        assertEquals("DONE", results().single().getString("outcome"))
        assertTrue(hands.calls.isEmpty())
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
        assertEquals("clear", pointed.last())
        hands.controllable = true
        screenNow = next
        sched.advance(GuideExecutor.LOOK_MS)
        assertEquals("clear", pointed.last())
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
    fun aRowWhoseNameSaysItIsSelectedNowIsDone() {
        fun rides(scooty: String, cab: String, first: Int) = view(
            "rides", "in.ride",
            el("e0", "Scooty ride. ₹97. $scooty", row = first), el("e1", "Cab ride. ₹281. $cab", row = 1 - first),
            el("e2", "Add stop", row = 3), el("e3", "Back", row = 4),
        )
        screenNow = rides("Not selected.", "Selected.", first = 1)
        command(begin(), step("tap", "e0"))
        sched.advance(5_000)
        assertTrue(results().isEmpty())
        screenNow = rides("Selected.", "Not selected.", first = 0)
        sched.advance(3_000)
        assertEquals("DONE", results().single().getString("outcome"))
    }

    @Test
    fun aFieldThatHidesItsTextIsReadThroughTheKeyboard() {
        command(begin(), step("type_text", "e2").put("text", "Old songs"))
        hands.typed = "old son"
        sched.advance(5_000)
        assertTrue(results().isEmpty())
        hands.typed = "Old songs "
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
        for (kind in listOf("SET_ALARM", "SET_TIMER", "SEND_TEXT", "OPEN_CALENDAR_EVENT", "DIAL", "SEARCH", "WRITE_EMAIL")) {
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
        assertEquals("clear", pointed.last())
        hands.controllable = true
        screenNow = next
        sched.advance(GuideExecutor.LOOK_MS)
        assertEquals("clear", pointed.last())
    }

    @Test
    fun anAimCarriesTheControlNotOnlyItsMiddle() {
        guide.aim(Aim(StepAction.TAP, page.elements[0], page))
        guide.tap(1f, 1f) { assertEquals(Outcome.DONE, it) }
        assertEquals("ring:Bluetooth", pointed.last())
    }

    // --- opening the app (guide_user_opens_apps) ------------------------------------------

    private class FakeOpener : ai.saarthi.action.core.AppOpener {
        val asked = mutableListOf<String>()
        var done: ((Outcome, String?) -> Unit)? = null
        var cancelled = 0

        override fun begin(packageName: String, name: String?, done: (Outcome, String?) -> Unit) {
            asked += "$packageName/$name"
            this.done = done
        }

        override fun cancel() {
            cancelled++
        }
    }

    private fun coreWith(opener: ai.saarthi.action.core.AppOpener?, isHome: (String) -> Boolean = { false }) = ActionRunCore(
        executor = guide, screen = { screenNow?.copy(snapshotId = "s${++captures}", capturedAtMs = sched.now) }, link = { sent += it },
        prompter = prompter, ui = ui, launcher = GuideLauncher(launcher), scheduler = sched, nextSeq = { ++seq }, guided = true,
        opener = opener, keepsPrivate = isHome,
    )

    private val openYouTube = JSONObject().put("action", "open_app").put("package", "com.google.android.youtube").put("label", "YouTube")

    @Test
    fun theUserOpensTheAppAndTheRunGoesOnWhenItIsOpen() {
        val opener = FakeOpener()
        core = coreWith(opener)
        command(begin(), openYouTube)
        assertEquals(listOf("com.google.android.youtube/YouTube"), opener.asked)
        assertEquals(emptyList<String>(), launcher.opened)
        assertFalse(ui.events.any { it.startsWith("acting") }) // never "Opening YouTube" before a yes
        sched.advance(120_000)
        assertTrue(results().isEmpty())
        opener.done!!(Outcome.DONE, null)
        sched.advance(2_000)
        assertEquals("DONE", ended().first)
    }

    @Test
    fun whyTheAppDidNotOpenIsToldToTheServer() {
        val opener = FakeOpener()
        core = coreWith(opener)
        command(begin(), openYouTube)
        opener.done!!(Outcome.REFUSED, "app_not_installed")
        assertEquals("REFUSED" to "app_not_installed", ended())
    }

    @Test
    fun settingsAreStillOpenedForTheUser() {
        val opener = FakeOpener()
        core = coreWith(opener)
        command(begin(), step("open_app").put("package", "com.android.settings"))
        assertEquals(listOf("app:com.android.settings"), launcher.opened)
        assertTrue(opener.asked.isEmpty())
    }

    @Test
    fun withTheSettingOffTheAppIsOpenedAsBefore() {
        command(begin(), openYouTube)
        assertEquals(listOf("app:com.google.android.youtube"), launcher.opened)
        assertTrue(ui.events.any { it.startsWith("acting") })
    }

    @Test
    fun stopAlsoEndsTheWaitForTheApp() {
        val opener = FakeOpener()
        core = coreWith(opener)
        command(begin(), openYouTube)
        core.stop()
        assertTrue(opener.cancelled > 0)
        opener.done!!(Outcome.DONE, null)
        sched.advance(5_000)
        assertTrue(results().isEmpty())
    }

    @Test
    fun theHomeScreenStaysOnThePhone() {
        screenNow = home
        core = coreWith(FakeOpener()) { it == home.packageName }
        begin()
        val screen = sent.first().getJSONObject("screen")
        assertEquals(0, screen.getJSONArray("elements").length())
        assertEquals(home.packageName, screen.getString("package"))
    }

    @Test
    fun aStuckUserIsOfferedAnotherWay() {
        command(begin(), step("tap", "e0"))
        sched.advance(41_000)
        assertEquals(listOf("hint", "stuck"), pointed.filter { it == "hint" || it == "stuck" })
        sched.advance(120_000)
        assertEquals("not hurried any more", 1, pointed.count { it == "hint" })
        guide.anotherWay()
        sched.advance(3_000)
        assertEquals("INVALID" to GuideExecutor.USER_STUCK, ended())
        assertEquals(emptyList<String>(), hands.calls)
    }

    @Test
    fun otherWordsInTheFieldAreToldToTheServer() {
        command(begin(), step("type_text", "e2").put("text", "Old songs"))
        sched.advance(3_000)
        screenNow = page.copy(elements = page.elements.map { if (it.id == "e2") it.copy(text = "New films") else it })
        sched.advance(6_000)
        assertTrue("the user may still be typing", results().isEmpty())
        sched.advance(9_000)
        assertEquals("INVALID" to GuideExecutor.TYPED_OTHER, ended())
    }

    @Test
    fun wordsThatWereInAnotherFieldBeforeProveNothing() {
        val form = page.copy(elements = page.elements + el("e6", "Old songs", role = "edit_text", row = 6))
        screenNow = form
        command(begin(), step("type_text", "e2").put("text", "Old songs"))
        sched.advance(5_000)
        assertTrue(results().isEmpty())
        screenNow = form.copy(elements = form.elements.map { if (it.id == "e2") it.copy(text = "old songs") else it })
        sched.advance(4_000)
        assertEquals("DONE", ended().first)
    }

    @Test
    fun noRingLiesOverANotification() {
        command(begin(), step("tap", "e0"))
        hands.covered = true
        sched.advance(2_000)
        assertEquals("clear", pointed.last())
        hands.covered = false
        sched.advance(2_000)
        assertEquals("ring:Bluetooth", pointed.last())
        assertTrue(results().isEmpty())
    }

    private fun marked(x: Double, y: Double) = JSONObject().put("action", "vision_tap").put("label", "the marked place")
        .put("risk", "medium").put("point_norm", JSONArray(listOf(x, y)))

    @Test
    fun aBarePlaceGetsARingWithAWarningAndIsNeverTapped() {
        command(begin(), marked(0.5, 0.95))
        sched.advance(5_000)
        assertEquals(listOf("ring::warning"), pointed)
        assertTrue(results().isEmpty())
        screenNow = next
        sched.advance(5_000)
        assertEquals("DONE", results().last().getString("outcome"))
        assertTrue(hands.calls.isEmpty())
    }

    @Test
    fun aBarePlaceOnAPageThatChangedMeanwhileIsNotShown() {
        val snap = begin()
        screenNow = next.copy(signature = "other")
        command(snap, marked(0.5, 0.95))
        sched.advance(3_000)
        assertTrue(pointed.none { it.startsWith("ring") })
        assertEquals("INVALID", results().last().getString("outcome"))
    }

    @Test
    fun theNotificationsPulledDownForAMomentDoNotEndTheRun() {
        val snap = begin()
        var looks = 0
        // Free at the first look of the step, covered at the second one.
        hands.onControlAsked = { if (++looks == 2) hands.controllable = false }
        command(snap, step("tap", "e0"))
        sched.advance(1_000)
        assertTrue(results().isEmpty())
        hands.onControlAsked = {}
        hands.controllable = true
        sched.advance(3_000)
        assertTrue(pointed.any { it.startsWith("ring:Bluetooth") })
        assertTrue(results().isEmpty())
    }
}
