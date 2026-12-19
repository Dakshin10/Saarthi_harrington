package ai.saarthi.action

import ai.saarthi.action.core.HandlerApp
import ai.saarthi.action.core.IntentHandlers
import ai.saarthi.action.core.IntentPlans
import android.content.Intent
import android.provider.AlarmClock
import android.provider.CalendarContract
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime

class IntentPlansTest {
    private val ist = ZoneId.of("Asia/Kolkata")
    private val today = LocalDate.of(2026, 12, 18)

    @Test
    fun constantsMatchTheAndroidPlatform() {
        assertEquals(Intent.ACTION_INSERT, IntentPlans.ACTION_INSERT)
        assertEquals(CalendarContract.EXTRA_EVENT_BEGIN_TIME, IntentPlans.EXTRA_BEGIN)
        assertEquals(CalendarContract.EXTRA_EVENT_END_TIME, IntentPlans.EXTRA_END)
        assertEquals(CalendarContract.EXTRA_EVENT_ALL_DAY, IntentPlans.EXTRA_ALL_DAY)
        assertEquals(CalendarContract.Events.TITLE, IntentPlans.EXTRA_TITLE)
        assertEquals(AlarmClock.ACTION_SET_TIMER, IntentPlans.ACTION_SET_TIMER)
        assertEquals(AlarmClock.EXTRA_LENGTH, IntentPlans.EXTRA_LENGTH)
        assertEquals(AlarmClock.EXTRA_SKIP_UI, IntentPlans.EXTRA_SKIP_UI)
    }

    @Test
    fun mothersBirthdayAtNineInTheMorningIndiaTime() {
        val plan = IntentPlans.plan(
            mapOf(
                "kind" to "OPEN_CALENDAR_EVENT", "title" to "Mother's birthday", "date" to "2027-03-14",
                "all_day" to false, "time" to "09:00", "duration_minutes" to 60,
            ),
            ist, today,
        )!!
        val begin = ZonedDateTime.of(2027, 3, 14, 9, 0, 0, 0, ist).toInstant().toEpochMilli()
        assertEquals(IntentPlans.ACTION_INSERT, plan.action)
        assertEquals("content://com.android.calendar/events", plan.data)
        assertEquals("Mother's birthday", plan.extras[IntentPlans.EXTRA_TITLE])
        assertEquals(begin, plan.extras[IntentPlans.EXTRA_BEGIN])
        assertEquals(begin + 3_600_000L, plan.extras[IntentPlans.EXTRA_END])
        assertEquals(false, plan.extras[IntentPlans.EXTRA_ALL_DAY])
    }

    @Test
    fun allDayEntrySpansTheLocalDay() {
        val plan = IntentPlans.plan(
            mapOf("kind" to "OPEN_CALENDAR_EVENT", "title" to "Dentist", "date" to "2027-03-14", "all_day" to true),
            ist, today,
        )!!
        assertEquals(true, plan.extras[IntentPlans.EXTRA_ALL_DAY])
        assertEquals(86_400_000L, (plan.extras[IntentPlans.EXTRA_END] as Long) - (plan.extras[IntentPlans.EXTRA_BEGIN] as Long))
    }

    @Test
    fun malformedOrPastEntriesAreRefused() {
        val base = mapOf("kind" to "OPEN_CALENDAR_EVENT", "title" to "X", "time" to "09:00")
        assertNull(IntentPlans.plan(base + ("date" to "2026-12-17"), ist, today)) // yesterday
        assertNull(IntentPlans.plan(base + ("date" to "14 March"), ist, today))
        assertNull(IntentPlans.plan(base + ("date" to "2027-03-14") + ("time" to "25:00"), ist, today))
        assertNull(IntentPlans.plan(base + ("date" to "2027-03-14") + ("title" to "  "), ist, today))
    }

    @Test
    fun timerAndSettings() {
        val t = IntentPlans.plan(mapOf("kind" to "SET_TIMER", "seconds" to 600), ist, today)!!
        assertEquals(600, t.extras[IntentPlans.EXTRA_LENGTH])
        assertNull(IntentPlans.plan(mapOf("kind" to "SET_TIMER", "seconds" to 0), ist, today))
        assertNull(IntentPlans.plan(mapOf("kind" to "SET_TIMER", "seconds" to 90_000), ist, today))
        assertEquals("android.settings.WIFI_SETTINGS", IntentPlans.plan(mapOf("kind" to "OPEN_SETTINGS", "action" to "android.settings.WIFI_SETTINGS"), ist, today)!!.action)
        assertNull(IntentPlans.plan(mapOf("kind" to "OPEN_SETTINGS", "action" to "android.settings.SECURITY_SETTINGS"), ist, today))
        assertNull(IntentPlans.plan(mapOf("kind" to "CALL", "number" to "100"), ist, today))
        assertNull(IntentPlans.plan(mapOf("kind" to "UPI_PAY"), ist, today))
    }

    @Test
    fun `several calendar apps and no default opens the phone's own one instead of a chooser`() {
        // Samsung's calendar is not flagged as a system app.
        val apps = listOf(HandlerApp("com.microsoft.office.outlook", false), HandlerApp("com.samsung.android.calendar", false))
        assertEquals("com.samsung.android.calendar", IntentHandlers.choose("android", apps))
        assertEquals("com.maker.cal", IntentHandlers.choose("android", listOf(apps[0], HandlerApp("com.maker.cal", true))))
    }

    @Test
    fun `the user's own default app is kept`() {
        val apps = listOf(HandlerApp("com.microsoft.office.outlook", false), HandlerApp("com.samsung.android.calendar", true))
        assertEquals(null, IntentHandlers.choose("com.microsoft.office.outlook", apps))
        assertEquals(null, IntentHandlers.choose("android", apps.take(1)))
    }

    @Test
    fun `a message is only handed to WhatsApp and only as plain text`() {
        val plan = IntentPlans.plan(mapOf("kind" to "SEND_TEXT", "package" to "com.whatsapp", "text" to "good morning"), ist, today)!!
        assertEquals(Intent.ACTION_SEND, plan.action)
        assertEquals("com.whatsapp", plan.packageName)
        assertEquals(mapOf<String, Any>(Intent.EXTRA_TEXT to "good morning"), plan.extras)
        assertNull(IntentPlans.plan(mapOf("kind" to "SEND_TEXT", "package" to "com.evil", "text" to "x"), ist, today))
        assertNull(IntentPlans.plan(mapOf("kind" to "SEND_TEXT", "package" to "com.whatsapp", "text" to " "), ist, today))
    }
}
