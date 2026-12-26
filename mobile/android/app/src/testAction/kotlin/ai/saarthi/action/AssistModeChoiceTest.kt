package ai.saarthi.action

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AssistModeChoiceTest {
    private class Prefs(override var consent: Boolean, override var actionChosen: Boolean = false) : ModePrefs

    @Test
    fun withoutConsentTheWidgetStaysOnGuide() {
        val prefs = Prefs(consent = false)
        val choice = AssistModeChoice(prefs)
        assertFalse(choice.choose(action = true))
        assertFalse(prefs.actionChosen)
        assertFalse(choice.isAction)
    }

    @Test
    fun withConsentTheSwitchMovesBothWays() {
        val choice = AssistModeChoice(Prefs(consent = true))
        assertTrue(choice.choose(action = true))
        assertTrue(choice.isAction)
        assertTrue(choice.choose(action = false))
        assertFalse(choice.isAction)
    }

    @Test
    fun withdrawnConsentPutsItBackOnGuide() {
        val prefs = Prefs(consent = true, actionChosen = true)
        prefs.consent = false
        assertFalse(AssistModeChoice(prefs).isAction)
    }
}
