package ai.saarthi.action

import ai.saarthi.action.core.HandlerApp
import ai.saarthi.action.core.IntentHandlers
import ai.saarthi.action.core.IntentPlans
import ai.saarthi.action.core.PhoneApps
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
        assertEquals(AlarmClock.ACTION_SET_ALARM, IntentPlans.ACTION_SET_ALARM)
        assertEquals(AlarmClock.EXTRA_HOUR, IntentPlans.EXTRA_HOUR)
        assertEquals(AlarmClock.EXTRA_MINUTES, IntentPlans.EXTRA_MINUTES)
        assertEquals(Intent.ACTION_DIAL, IntentPlans.ACTION_DIAL)
        assertEquals(Intent.ACTION_SEARCH, IntentPlans.ACTION_SEARCH)
        assertEquals(Intent.ACTION_VIEW, IntentPlans.ACTION_VIEW)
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
    fun `a settings page opens in Settings even when a file manager claims it too`() {
        val apps = listOf(HandlerApp("com.sec.android.app.myfiles", false), HandlerApp("com.android.settings", false))
        assertEquals("com.android.settings", IntentHandlers.choose("android", apps))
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

    private fun planOf(vararg spec: Pair<String, Any?>) = IntentPlans.plan(mapOf(*spec), ist, today)

    @Test
    fun `an alarm is set for a real time of day and shown`() {
        val plan = planOf("kind" to "SET_ALARM", "hour" to 6, "minutes" to 30)!!
        assertEquals(AlarmClock.ACTION_SET_ALARM, plan.action)
        assertEquals(6, plan.extras[AlarmClock.EXTRA_HOUR])
        assertEquals(30, plan.extras[AlarmClock.EXTRA_MINUTES])
        assertEquals(false, plan.extras[AlarmClock.EXTRA_SKIP_UI])
        assertNull(planOf("kind" to "SET_ALARM", "hour" to 24, "minutes" to 0))
        assertNull(planOf("kind" to "SET_ALARM", "hour" to 6))
    }

    @Test
    fun anEmailIsFilledInAndNeverSent() {
        val plan = planOf("kind" to "WRITE_EMAIL", "to" to "test@example.com", "subject" to "Leave", "text" to "I am unwell & need rest")!!
        assertEquals(android.content.Intent.ACTION_SENDTO, plan.action)
        assertEquals("mailto:test@example.com?subject=Leave&body=I%20am%20unwell%20%26%20need%20rest", plan.data)
    }

    @Test
    fun anUnknownAddressStaysEmptyAndABadOneIsRefused() {
        assertEquals("mailto:?body=Hello", planOf("kind" to "WRITE_EMAIL", "to" to "", "text" to "Hello")!!.data)
        assertNull(planOf("kind" to "WRITE_EMAIL", "to" to "a@b.com?cc=x@y.com", "text" to "Hello"))
        assertNull(planOf("kind" to "WRITE_EMAIL", "to" to "", "text" to " "))
        assertEquals("mailto:?", planOf("kind" to "WRITE_EMAIL", "to" to "", "text" to "", "empty" to true)!!.data)
    }

    @Test
    fun `a number is only typed into the dialer and short numbers and codes are refused`() {
        val plan = planOf("kind" to "DIAL", "number" to "+919876543210")!!
        assertEquals(Intent.ACTION_DIAL, plan.action)
        assertEquals("tel:+919876543210", plan.data)
        for (bad in listOf("100", "112", "*121#", "98765 43210", "12345678;ext=1", "")) {
            assertNull(bad, planOf("kind" to "DIAL", "number" to bad))
        }
    }

    @Test
    fun `a search opens only YouTube, Maps, Chrome or the Play Store and its words cannot change the address`() {
        val words = "tea & snacks #1?x=y"
        val maps = planOf("kind" to "SEARCH", "package" to IntentPlans.MAPS, "query" to words)!!
        assertEquals("geo:0,0?q=tea+%26+snacks+%231%3Fx%3Dy", maps.data)
        assertEquals(IntentPlans.MAPS, maps.packageName)
        val web = planOf("kind" to "SEARCH", "package" to IntentPlans.CHROME, "query" to words)!!
        assertEquals("https://www.google.com/search?q=tea+%26+snacks+%231%3Fx%3Dy", web.data)
        val store = planOf("kind" to "SEARCH", "package" to IntentPlans.PLAY_STORE, "query" to words)!!
        assertEquals("market://search?q=tea+%26+snacks+%231%3Fx%3Dy", store.data)
        assertEquals(IntentPlans.PLAY_STORE, store.packageName)
        val tube = planOf("kind" to "SEARCH", "package" to IntentPlans.YOUTUBE, "query" to words)!!
        assertEquals(words, tube.extras[IntentPlans.EXTRA_QUERY])
        val play = planOf("kind" to "SEARCH", "package" to IntentPlans.YOUTUBE, "query" to words, "play" to true)!!
        assertEquals(listOf(IntentPlans.ACTION_PLAY, IntentPlans.YOUTUBE, words), listOf(play.action, play.packageName, play.extras[IntentPlans.EXTRA_QUERY]))
        assertNull(planOf("kind" to "SEARCH", "package" to "com.evil", "query" to "x"))
        assertNull(planOf("kind" to "SEARCH", "package" to IntentPlans.MAPS, "query" to " "))
        assertNull(planOf("kind" to "SEARCH", "package" to IntentPlans.MAPS, "query" to "x".repeat(101)))
    }

    @Test
    fun `the settings pages the server asks for may be opened`() {
        for (page in listOf(
            "android.settings.TEXT_READING_SETTINGS",
            "android.settings.ZEN_MODE_SETTINGS", "android.settings.AUTO_ROTATE_SETTINGS",
            "android.settings.DARK_THEME_SETTINGS", "android.intent.action.POWER_USAGE_SUMMARY",
        )) {
            assertEquals(page, planOf("kind" to "OPEN_SETTINGS", "action" to page)!!.action)
        }
    }

    @Test
    fun `a missing everyday app is replaced by the phone maker's own`() {
        org.junit.Assert.assertTrue("com.miui.calculator" in PhoneApps.candidates("com.google.android.calculator"))
        val clocks = PhoneApps.candidates("com.google.android.deskclock")
        assertEquals("com.google.android.deskclock", clocks.first())
        assertEquals(true, "com.sec.android.app.clockpackage" in clocks && "com.android.BBKClock" in clocks)
        assertEquals(listOf("com.whatsapp"), PhoneApps.candidates("com.whatsapp"))
        assertEquals(emptyList<String>(), PhoneApps.candidates("com.phonepe.app"))
    }
}
