package ai.saarthi.action.core

import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeParseException

/** A platform intent described without Android types (built into an Intent by the launcher). */
data class IntentPlan(
    val action: String,
    val data: String? = null,
    val mimeType: String? = null,
    val extras: Map<String, Any> = emptyMap(),
    /** Set when only this app may open the intent. */
    val packageName: String? = null,
)

/**
 * The intent rung on the phone. Only four kinds exist: a prefilled calendar entry (the user still
 * saves it, after a confirm), a timer, WhatsApp's own "Send to..." list with the message filled in
 * (the user still confirms Send), and an allow-listed settings page. Nothing here can call,
 * pay or send. Pure Kotlin, so the builders are unit-tested.
 */
object IntentPlans {
    // Values of android.provider.CalendarContract / AlarmClock / Intent constants (checked in tests).
    const val ACTION_INSERT = "android.intent.action.INSERT"
    const val ACTION_SEND = "android.intent.action.SEND"
    const val EXTRA_TEXT = "android.intent.extra.TEXT"
    private const val MAX_TEXT = 300
    private val MESSAGING_PACKAGES = setOf("com.whatsapp", "com.whatsapp.w4b")
    const val CALENDAR_EVENTS_URI = "content://com.android.calendar/events"

    /** Set explicitly: Android adds it at launch, and only then do other calendar apps match. */
    const val CALENDAR_EVENTS_TYPE = "vnd.android.cursor.dir/event"
    const val EXTRA_BEGIN = "beginTime"
    const val EXTRA_END = "endTime"
    const val EXTRA_ALL_DAY = "allDay"
    const val EXTRA_TITLE = "title"
    const val ACTION_SET_TIMER = "android.intent.action.SET_TIMER"
    const val EXTRA_LENGTH = "android.intent.extra.alarm.LENGTH"
    const val EXTRA_SKIP_UI = "android.intent.extra.alarm.SKIP_UI"

    private const val MAX_TITLE = 80
    private const val MAX_TIMER_SECONDS = 24 * 3600

    /** Settings pages the agent may open. Security, accounts and app-permission pages are not here. */
    val SETTINGS_ACTIONS = setOf(
        "android.settings.SETTINGS",
        "android.settings.WIFI_SETTINGS",
        "android.settings.WIRELESS_SETTINGS",
        "android.settings.BLUETOOTH_SETTINGS",
        "android.settings.DISPLAY_SETTINGS",
        "android.settings.SOUND_SETTINGS",
        "android.settings.ACCESSIBILITY_SETTINGS",
        "android.settings.LOCATION_SOURCE_SETTINGS",
        "android.settings.AIRPLANE_MODE_SETTINGS",
        "android.settings.DATE_SETTINGS",
        "android.settings.LOCALE_SETTINGS",
        "android.settings.INTERNAL_STORAGE_SETTINGS",
        "android.settings.BATTERY_SAVER_SETTINGS",
        "android.settings.NFC_SETTINGS",
    )

    /** Null when the spec is not one of the allowed kinds or is malformed. */
    fun plan(spec: Map<String, Any?>, zone: ZoneId, today: LocalDate = LocalDate.now(zone)): IntentPlan? =
        when (spec["kind"]) {
            "OPEN_CALENDAR_EVENT" -> calendar(spec, zone, today)
            "SET_TIMER" -> timer(spec)
            "SEND_TEXT" -> sendText(spec)
            "OPEN_SETTINGS" -> (spec["action"] as? String)?.takeIf { it in SETTINGS_ACTIONS }?.let { IntentPlan(it) }
            else -> null
        }

    fun calendar(spec: Map<String, Any?>, zone: ZoneId, today: LocalDate): IntentPlan? {
        val title = (spec["title"] as? String)?.trim()?.take(MAX_TITLE)?.ifEmpty { null } ?: return null
        val date = try {
            LocalDate.parse(spec["date"] as? String ?: return null)
        } catch (_: DateTimeParseException) {
            return null
        }
        // An entry for the past is a misheard date: the server asks instead.
        if (date.isBefore(today)) return null
        val allDay = spec["all_day"] == true || spec["time"] == null
        val begin: Long
        val end: Long
        if (allDay) {
            begin = date.atStartOfDay(zone).toInstant().toEpochMilli()
            end = date.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli()
        } else {
            val time = try {
                LocalTime.parse(spec["time"] as String)
            } catch (_: DateTimeParseException) {
                return null
            }
            val minutes = (spec["duration_minutes"] as? Number)?.toLong()?.coerceIn(5, 24 * 60) ?: 60L
            val start = date.atTime(time).atZone(zone)
            begin = start.toInstant().toEpochMilli()
            end = start.plusMinutes(minutes).toInstant().toEpochMilli()
        }
        return IntentPlan(
            action = ACTION_INSERT,
            data = CALENDAR_EVENTS_URI,
            mimeType = CALENDAR_EVENTS_TYPE,
            extras = mapOf(EXTRA_TITLE to title, EXTRA_BEGIN to begin, EXTRA_END to end, EXTRA_ALL_DAY to allDay),
        )
    }

    /**
     * Hands a text to WhatsApp's own "Send to..." list. It sends nothing: the user's person is
     * picked on that list and Send is pressed only after the confirm card.
     */
    fun sendText(spec: Map<String, Any?>): IntentPlan? {
        val pkg = (spec["package"] as? String)?.takeIf { it in MESSAGING_PACKAGES } ?: return null
        val text = (spec["text"] as? String)?.trim()?.takeIf { it.isNotEmpty() && it.length <= MAX_TEXT } ?: return null
        return IntentPlan(ACTION_SEND, mimeType = "text/plain", extras = mapOf(EXTRA_TEXT to text), packageName = pkg)
    }

    fun timer(spec: Map<String, Any?>): IntentPlan? {
        val seconds = (spec["seconds"] as? Number)?.toInt() ?: return null
        if (seconds !in 1..MAX_TIMER_SECONDS) return null
        // The clock app shows the running timer, so the user sees what was set.
        return IntentPlan(ACTION_SET_TIMER, extras = mapOf(EXTRA_LENGTH to seconds, EXTRA_SKIP_UI to false))
    }
}

/** An app that can handle an intent. */
data class HandlerApp(val packageName: String, val preinstalled: Boolean)

/**
 * Picks the app for an intent when the phone has several and no default. Without this, Android shows
 * "Complete action using", a list the user did not ask for.
 */
object IntentHandlers {
    /**
     * Package to open directly, or null to launch the intent unchanged: the user already has a
     * default ([resolved] is one of [handlers]), or no phone app handles it.
     */
    fun choose(resolved: String?, handlers: List<HandlerApp>): String? {
        if (handlers.any { it.packageName == resolved }) return null
        return PHONE_APPS.firstOrNull { p -> handlers.any { it.packageName == p } }
            ?: handlers.firstOrNull { it.preinstalled }?.packageName
    }

    /** Phone makers' own calendar and clock apps. Some (Samsung's) do not carry the system flag. */
    private val PHONE_APPS = listOf(
        "com.samsung.android.calendar",
        "com.bbk.calendar",
        "com.coloros.calendar",
        "com.android.calendar",
        "com.google.android.calendar",
        "com.sec.android.app.clockpackage",
        "com.android.BBKClock",
        "com.coloros.alarmclock",
        "com.android.deskclock",
        "com.google.android.deskclock",
    )
}
