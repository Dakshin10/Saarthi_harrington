package ai.saarthi.action

import ai.saarthi.action.widget.WidgetButtons
import ai.saarthi.action.widget.WidgetKind
import ai.saarthi.voice.WidgetTap
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class WidgetButtonsTest {
    @Test
    fun everyButtonHasItsOwnRequestCodeAndData() {
        val all = WidgetButtons.all
        assertEquals(all.size, all.map { it.requestCode }.toSet().size)
        assertEquals(all.size, all.map { it.data }.toSet().size)
    }

    @Test
    fun actionOpensTheAppOnlyToAskForConsent() {
        assertEquals(true, WidgetButtons.chooseAction(consent = false).opensApp)
        assertEquals(false, WidgetButtons.chooseAction(consent = true).opensApp)
        assertEquals(false, WidgetButtons.chooseGuide.opensApp)
    }

    @Test
    fun theFourShortcutsEachAskTheirOwnThing() {
        val shortcuts = with(WidgetButtons) { listOf(openApp, message, call, event) }
        assertEquals(
            listOf(WidgetTap.OPEN_APP, WidgetTap.MESSAGE, WidgetTap.CALL, WidgetTap.EVENT),
            shortcuts.map { it.action },
        )
        assertEquals(true, shortcuts.all { it.opensApp })
    }

    @Test
    fun onlyKnownWidgetsCanBeAdded() {
        assertEquals(listOf("talk", "mode", "shortcuts", "small"), WidgetKind.entries.map { it.code })
        for (kind in WidgetKind.entries) assertEquals(kind, WidgetKind.of(kind.code))
        assertEquals(null, WidgetKind.of("other"))
        assertEquals(null, WidgetKind.of(null))
    }

    @Test
    fun everyButtonSendsATapTheAppAccepts() {
        for (b in WidgetButtons.all) {
            assertNotNull(b.data, WidgetTap.parse(WidgetTap.INTENT_ACTION, b.action, b.mode))
        }
    }
}
