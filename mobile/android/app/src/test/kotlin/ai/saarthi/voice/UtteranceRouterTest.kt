package ai.saarthi.voice

import ai.saarthi.voice.UtteranceRouter.Route
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UtteranceRouterTest {
    private val router = UtteranceRouter(
        isSafetyRisk = { it.contains("otp", ignoreCase = true) },
        isMedicine = { it.contains("tablet", ignoreCase = true) },
    )

    @Test
    fun `safety wins over medicine and controls`() {
        assertEquals(Route.Safety, router.route("bank wants my OTP tablet", guideActive = true))
    }

    @Test
    fun `medicine wins over guide controls and questions`() {
        assertEquals(Route.Medicine, router.route("which tablet now", guideActive = true))
    }

    @Test
    fun `guide controls only while a guide runs`() {
        assertEquals(Route.Control(ControlGrammar.Command.WHERE), router.route("where is it?", guideActive = true))
        assertEquals(Route.NewRequest, router.route("where is it?", guideActive = false))
    }

    @Test
    fun `mid-guide questions go to ask and new tasks ask to switch`() {
        assertEquals(Route.AskDuringGuide, router.route("what is this button", guideActive = true))
        assertEquals(Route.TaskSwitch, router.route("actually I want to call my son", guideActive = true))
        assertEquals(Route.TaskSwitch, router.route("open YouTube", guideActive = true))
        assertEquals(Route.TaskSwitch, router.route("बेटे को कॉल करो", guideActive = true))
    }

    @Test
    fun `blank speech is empty`() {
        assertEquals(Route.Empty, router.route("   ", guideActive = true))
    }

    @Test
    fun `questions are never task switches`() {
        assertFalse(TaskSwitchDetector.isNewTask("can I open this?"))
        assertFalse(TaskSwitchDetector.isNewTask("how do I call from here"))
        assertFalse(TaskSwitchDetector.isNewTask("இது என்ன"))
        assertTrue(TaskSwitchDetector.isNewTask("help me send a photo"))
        assertTrue(TaskSwitchDetector.isNewTask("youtube thira"))
    }
}
