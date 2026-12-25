package ai.saarthi.action

import ai.saarthi.action.core.RunSteps
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class RunStepsTest {
    @Test
    fun onlyTheLatestStepIsShownWithoutAFullStop() {
        assertNull(RunSteps().current)
        assertEquals("Opening WhatsApp", RunSteps().plus("Opening WhatsApp…").current)
        assertEquals("Finding your chat", RunSteps().plus("Opening WhatsApp…").plus("Finding your chat.").current)
    }

    @Test
    fun aBlankCaptionKeepsTheStep() {
        assertEquals("One", RunSteps().plus("One").plus(" ").current)
    }
}
