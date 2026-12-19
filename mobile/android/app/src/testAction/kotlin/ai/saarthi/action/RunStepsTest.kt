package ai.saarthi.action

import ai.saarthi.action.core.RunSteps
import ai.saarthi.action.core.RunSteps.Mark.CURRENT
import ai.saarthi.action.core.RunSteps.Mark.DONE
import ai.saarthi.action.core.RunSteps.Mark.PENDING
import ai.saarthi.action.core.RunSteps.Row
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RunStepsTest {
    private fun steps(vararg captions: String) = captions.fold(RunSteps()) { steps, caption -> steps.plus(caption) }

    @Test
    fun theLastStepIsTheCurrentOne() {
        val rows = steps("Opening WhatsApp…", "Finding your chat.").rows("Asking you")
        assertEquals(listOf(Row("Opening WhatsApp", DONE), Row("Finding your chat", CURRENT)), rows)
    }

    @Test
    fun theListIsShownFromTheSecondStepOn() {
        assertFalse(steps("One").worthListing)
        assertTrue(steps("One", "Two").worthListing)
    }

    @Test
    fun aRepeatedOrBlankCaptionAddsNothing() {
        assertEquals(steps("One", "Two"), steps("One", "Two", "Two.", " "))
    }

    @Test
    fun goingBackDropsTheLaterSteps() {
        assertEquals(listOf(Row("One", CURRENT)), steps("One", "Two", "One").rows(""))
    }

    @Test
    fun theComingQuestionWaitsAtTheEnd() {
        val rows = steps("One", "Two").askingLater().rows("Waiting for your yes")
        assertEquals(Row("Waiting for your yes", PENDING), rows.last())
    }

    @Test
    fun yesTurnsTheQuestionIntoAFinishedStep() {
        val confirmed = steps("One").askingLater().confirmed("Asked you")
        assertEquals(listOf(Row("One", DONE), Row("Asked you", DONE)), confirmed.rows("Asked you"))
        assertEquals(Row("Sending", CURRENT), confirmed.plus("Sending").rows("Asked you").last())
    }

    @Test
    fun onlyTheLatestRowsAreKept() {
        val rows = steps("1", "2", "3", "4", "5").askingLater().rows("ask")
        assertEquals(listOf("3", "4", "5", "ask"), rows.map { it.label })
    }
}
