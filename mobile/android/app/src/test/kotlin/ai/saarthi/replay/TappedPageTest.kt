package ai.saarthi.replay

import ai.saarthi.net.model.NavGraphNodeDto
import ai.saarthi.net.model.NavGraphSubsetDto
import ai.saarthi.net.model.NodeMatcherDto
import ai.saarthi.net.model.ScreenSpecDto
import ai.saarthi.net.model.ScrollHint
import ai.saarthi.net.model.WindowKind
import ai.saarthi.resolve.EscalationLadder
import ai.saarthi.resolve.GuidanceStepNavigator.StepSpec
import ai.saarthi.resolve.LocalNavGraph
import ai.saarthi.resolve.PostSpec
import ai.saarthi.resolve.PostconditionEvaluator.Postcondition
import ai.saarthi.resolve.ScrollHintState
import ai.saarthi.session.GuidanceSessionController.Effect
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** F8, Galaxy S24 FE: Display opened, but "Screen timeout" was below the fold, so it said "go back". */
class TappedPageTest {
    private val pkg = "com.android.settings"
    private fun labels(vararg l: String) = Postcondition.AnyOfLabels(l.toList(), pkg)
    private val steps = listOf(
        StepSpec(stepId = "d", caption = "Tap Display", speechText = "d", labels = listOf("Display"), expectedAfter = labels("Screen timeout")),
        StepSpec(stepId = "t", caption = "Tap Screen timeout", speechText = "t", labels = listOf("Screen timeout"), expectedAfter = labels("2 minutes")),
        StepSpec(stepId = "m", caption = "Tap 2 minutes", speechText = "m", labels = listOf("2 minutes")),
    )

    private fun rows(vararg names: String) = names.mapIndexed { i, n -> Fx.row("r_$n", n, y = 0.12f + i * 0.08f) }.toTypedArray()
    private val home = Fx.screen(pkg, *rows("Connections", "Sounds", "Notifications", "Display"), activity = "Settings")
    private val display = Fx.screen(pkg, Fx.title("Display"), *rows("Brightness", "Motion smoothness", "Screen mode"), activity = "SubSettings")

    private fun runner() = ReplayRunner(Recipes.Loaded(steps, null, pkg)).also { it.settleOn(home) }

    @Test
    fun `the page the tapped row opened is the next step, even with the next item below the fold`() {
        val r = runner()
        r.tapTarget().settleOn(display)
        assertEquals(1, r.index)
        assertEquals(0, r.wrongVerdictsShown)
    }

    @Test
    fun `a check in the middle of the page animation does not lose the tap`() {
        val r = runner()
        val moving = Fx.screen(pkg, *home.nodes.toTypedArray(), top = WindowKind.DIALOG, activity = "Settings")
        r.tapTarget().settleOn(moving).settleOn(display)
        assertEquals(1, r.index)
        assertEquals("no 'go back'", 0, r.wrongVerdictsShown)
    }

    @Test
    fun `a page opened by another button is still a wrong turn`() {
        val r = runner()
        r.tapOther("Sounds").settleOn(Fx.screen(pkg, Fx.title("Sounds"), *rows("Ringtone", "Volume"), activity = "SubSettings"))
        assertEquals(0, r.index)
        assertFalse(r.effects.any { it is Effect.GoToStep })
    }

    @Test
    fun `an authored screen check does not turn the right tap into a wrong turn`() {
        val authored = steps.map { it.copy(pre = ai.saarthi.net.model.ScreenSpecDto(pkg, mustHave = listOf(
            ai.saarthi.net.model.NodeMatcherDto(textAny = it.labels))), post = PostSpec.Legacy(labels("Screen timeout"))) }
        val r = ReplayRunner(Recipes.Loaded(authored, null, pkg)).also { it.settleOn(home) }
        r.tapTarget().settleOn(display)
        assertEquals(1, r.index)
        assertEquals(0, r.wrongVerdictsShown)
    }

    // The phone holds a stored map of Settings, and it knows the Display page (2026-12-24, 5 of 5 runs).
    private fun mapNode(sig: String, title: String, row: String) = NavGraphNodeDto(
        sig, ScreenSpecDto(pkg, titleAny = listOf(title), mustHave = listOf(NodeMatcherDto(textAny = listOf(row)))),
    )
    private val map = LocalNavGraph(NavGraphSubsetDto(pkg, nodes = listOf(mapNode("home", "Settings", "Connections"),
        mapNode("display", "Display", "Brightness"), mapNode("sounds", "Sounds", "Ringtone")), edges = emptyList()))
    private fun mapped() = ReplayRunner(Recipes.Loaded(steps, null, pkg), navGraph = map).also { it.settleOn(home) }
    private val canScroll = EscalationLadder.Context(hasScrollableContainer = true, scrollExhausted = false, hasOverflowMenu = false,
        replanAvailable = true, visionEnabled = false, sensitiveScreen = false)

    @Test
    fun `the opened page is not wrong on later checks either, so the scroll hint gets its turn`() {
        val r = mapped()
        r.tapTarget().settleOn(display)
        assertEquals(1, r.index)
        r.controller.onTargetMissing(canScroll)
        repeat(3) { r.settleOn(display) }
        assertEquals("no 'go back'", 0, r.wrongVerdictsShown)
        assertTrue(r.controller.onTargetMissing(canScroll).contains(Effect.ScrollHint(down = true)))
        r.settleOn(display)
        assertEquals("still none while scrolling", 0, r.wrongVerdictsShown)
    }

    @Test
    fun `once scrolling has run out the page can be called wrong`() {
        val r = mapped()
        r.tapTarget().settleOn(display)
        repeat(2) { r.controller.onTargetMissing(canScroll) }
        r.controller.onTargetMissing(canScroll.copy(scrollExhausted = true))
        repeat(3) { r.settleOn(display) }
        assertTrue(r.wrongVerdictsShown > 0)
    }

    @Test
    fun `another button pressed on the opened page is still a wrong turn`() {
        val r = mapped()
        r.tapTarget().settleOn(display)
        r.tapOther("Brightness").settleOn(Fx.screen(pkg, Fx.title("Sounds"), *rows("Ringtone", "Volume"), activity = "SubSettings"))
        repeat(2) { r.settleOn(Fx.screen(pkg, Fx.title("Sounds"), *rows("Ringtone", "Volume"), activity = "SubSettings")) }
        assertTrue(r.wrongVerdictsShown > 0)
    }

    @Test
    fun `the scroll hint waits for the user to scroll`() {
        val s = ScrollHintState().apply { start(ScrollHint.DOWN) }
        s.onHintShown()
        assertTrue("a still screen is not a finished list", s.waitingForScroll)
        s.onUserScrolled()
        assertFalse(s.waitingForScroll)
        s.onHintShown()
        s.start(ScrollHint.DOWN)
        assertFalse("a new step starts fresh", s.waitingForScroll)
    }

    @Test
    fun `the list that can scroll decides, not the container around it`() {
        // Samsung Settings: the outer ScrollView is at its end while the list inside goes on.
        fun box(id: String, fwd: Boolean, back: Boolean) =
            Fx.node(id, b = listOf(0f, 0f, 1f, 1f)).copy(scrollable = true, canScrollForward = fwd, canScrollBackward = back)
        assertEquals(true to true, ScrollHintState.reach(listOf(box("outer", false, true), box("list", true, false))))
        assertEquals(false to false, ScrollHintState.reach(listOf(box("list", false, false))))
        val carousel = Fx.node("cards", b = listOf(0.17f, 0.09f, 0.83f, 0.25f)).copy(scrollable = true, canScrollForward = true)
        assertEquals("a small sideways carousel is not the list", false to true, ScrollHintState.reach(listOf(carousel, box("list", false, true))))
        assertEquals(null, ScrollHintState.reach(emptyList()))
        assertTrue(ScrollHintState.reach(listOf(carousel)) != null)
    }
}
