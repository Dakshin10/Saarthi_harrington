package ai.saarthi.voice

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WidgetTapTest {
    private fun parse(action: String?, mode: String? = null, intent: String? = WidgetTap.INTENT_ACTION) =
        WidgetTap.parse(intent, action, mode)

    @Test
    fun everyListedActionIsAccepted() {
        for (action in listOf("talk", "open_app", "message", "call", "event")) {
            assertEquals(WidgetTap(action, null), parse(action))
        }
    }

    @Test
    fun aModeIsAcceptedAloneOrWithAnAction() {
        assertEquals(WidgetTap("talk", "guide"), parse("talk", "guide"))
        assertEquals(WidgetTap(null, "action"), parse(null, "action"))
    }

    @Test
    fun freeTextFromAnotherAppIsRefused() {
        for (text in listOf("call 1930", "Open YouTube", "TALK", "talk ", "", "event\n")) assertNull(parse(text))
    }

    @Test
    fun oneUnknownValueRefusesTheWholeTap() {
        assertNull(parse("talk", "admin"))
        assertNull(parse("pay", "guide"))
    }

    @Test
    fun anEmptyOrOrdinaryLaunchIsNoTap() {
        assertNull(parse(null, null))
        assertNull(parse("talk", intent = "android.intent.action.MAIN"))
        assertNull(parse("talk", intent = null))
    }

    @Test
    fun aTapIsUsedOnce() {
        PendingWidgetTap.set(WidgetTap("talk", null), nowMs = 1_000L)
        assertEquals(WidgetTap("talk", null), PendingWidgetTap.take(nowMs = 2_000L))
        assertNull(PendingWidgetTap.take(nowMs = 2_000L))
    }

    @Test
    fun anOldTapIsDropped() {
        PendingWidgetTap.set(WidgetTap("talk", null), nowMs = 0L)
        assertNull(PendingWidgetTap.take(nowMs = PendingWidgetTap.MAX_AGE_MS + 1))
    }

    @Test
    fun recentAppsAndARebuiltScreenAreNotNewTaps() {
        assertEquals(true, WidgetTap.isNewTap(restored = false, launchFlags = 0))
        assertEquals(false, WidgetTap.isNewTap(restored = true, launchFlags = 0))
        // Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY, set when the app is opened from recent apps.
        assertEquals(false, WidgetTap.isNewTap(restored = false, launchFlags = 0x10000000 or 0x00100000))
    }
}
