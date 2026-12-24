package ai.saarthi.replay

import ai.saarthi.net.model.WindowKind
import ai.saarthi.resolve.GuidanceStepNavigator.StepSpec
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
