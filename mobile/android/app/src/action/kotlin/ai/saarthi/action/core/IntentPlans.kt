package ai.saarthi.action.core

import java.net.URLEncoder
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
 * The intent rung on the phone. Only these kinds exist: a prefilled calendar entry (the user still
 * saves it, after a confirm), a timer, an alarm, the dialer with a number typed in (the user presses
 * call), a search in YouTube, Maps or Chrome, WhatsApp's own "Send to..." list with the message
 * filled in (the user still confirms Send), an email with its text filled in (the user taps Send), and an allow-listed settings page. Nothing here can
 * call, pay or send. Pure Kotlin, so the builders are unit-tested.
 */
object IntentPlans {
    // Values of android.provider.CalendarContract / AlarmClock / Intent constants (checked in tests).
    const val ACTION_INSERT = "android.intent.action.INSERT"
    const val ACTION_SENDTO = "android.intent.action.SENDTO"
    private const val MAX_SUBJECT = 120
    private const val MAX_EMAIL = 1_200
    private val ADDRESS = Regex("^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\\.[A-Za-z0-9-]+)+$")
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
    const val ACTION_SET_ALARM = "android.intent.action.SET_ALARM"
    const val EXTRA_HOUR = "android.intent.extra.alarm.HOUR"
    const val EXTRA_MINUTES = "android.intent.extra.alarm.MINUTES"

    /** Opens the dialer only. ACTION_CALL, which places the call, must never appear here. */
    const val ACTION_DIAL = "android.intent.action.DIAL"
    const val ACTION_SEARCH = "android.intent.action.SEARCH"
    const val ACTION_PLAY = "android.media.action.MEDIA_PLAY_FROM_SEARCH"
    const val ACTION_VIEW = "android.intent.action.VIEW"
    const val EXTRA_QUERY = "query"
    const val YOUTUBE = "com.google.android.youtube"
    const val MAPS = "com.google.android.apps.maps"
    const val CHROME = "com.android.chrome"
    const val PLAY_STORE = "com.android.vending"
    const val TEXT_SIZE_PAGE = "android.settings.TEXT_READING_SETTINGS"
    const val DISPLAY_PAGE = "android.settings.DISPLAY_SETTINGS"
    private const val MAX_QUERY = 100

    /** At least 7 digits: short numbers are emergency and service lines. No codes (* or #). */
    private val DIALABLE = Regex("^\\+?[0-9]{7,15}$")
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
        DISPLAY_PAGE,
        TEXT_SIZE_PAGE,
        "android.settings.SOUND_SETTINGS",
        "android.settings.ACCESSIBILITY_SETTINGS",
        "android.settings.LOCATION_SOURCE_SETTINGS",
        "android.settings.AIRPLANE_MODE_SETTINGS",
        "android.settings.DATE_SETTINGS",
        "android.settings.LOCALE_SETTINGS",
        "android.settings.INTERNAL_STORAGE_SETTINGS",
        "android.settings.BATTERY_SAVER_SETTINGS",
        "android.settings.NFC_SETTINGS",
        "android.settings.ZEN_MODE_SETTINGS",
        "android.settings.AUTO_ROTATE_SETTINGS",
        "android.settings.DARK_THEME_SETTINGS",
        "android.settings.DEVICE_INFO_SETTINGS",
        "android.intent.action.POWER_USAGE_SUMMARY",
    )

    /** Null when the spec is not one of the allowed kinds or is malformed. */
    fun plan(spec: Map<String, Any?>, zone: ZoneId, today: LocalDate = LocalDate.now(zone)): IntentPlan? =
        when (spec["kind"]) {
            "OPEN_CALENDAR_EVENT" -> calendar(spec, zone, today)
            "SET_TIMER" -> timer(spec)
            "SET_ALARM" -> alarm(spec)
            "DIAL" -> dial(spec)
            "SEARCH" -> search(spec)
            "SEND_TEXT" -> sendText(spec)
            "WRITE_EMAIL" -> email(spec)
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

    /** Fills an email in. An unknown address stays empty; the user checks it and taps Send. */
    fun email(spec: Map<String, Any?>): IntentPlan? {
        val to = (spec["to"] as? String).orEmpty().trim()
        if (to.isNotEmpty() && !ADDRESS.matches(to)) return null
        val subject = (spec["subject"] as? String).orEmpty().trim().take(MAX_SUBJECT)
        // Without text something went wrong, unless the user asked for an empty email to write in.
        val text = (spec["text"] as? String)?.trim()
            ?.takeIf { (it.isNotEmpty() || spec["empty"] == true) && it.length <= MAX_EMAIL } ?: return null
        val parts = listOf("subject" to subject, "body" to text).filter { it.second.isNotEmpty() }
        // A space is %20 in an address of this kind, never "+".
        val query = parts.joinToString("&") { (key, value) -> "$key=${URLEncoder.encode(value, "UTF-8").replace("+", "%20")}" }
        return IntentPlan(ACTION_SENDTO, data = "mailto:$to?$query")
    }

    fun timer(spec: Map<String, Any?>): IntentPlan? {
        val seconds = (spec["seconds"] as? Number)?.toInt() ?: return null
        if (seconds !in 1..MAX_TIMER_SECONDS) return null
        // The clock app shows the running timer, so the user sees what was set.
        return IntentPlan(ACTION_SET_TIMER, extras = mapOf(EXTRA_LENGTH to seconds, EXTRA_SKIP_UI to false))
    }

    fun alarm(spec: Map<String, Any?>): IntentPlan? {
        val hour = (spec["hour"] as? Number)?.toInt()?.takeIf { it in 0..23 } ?: return null
        val minutes = (spec["minutes"] as? Number)?.toInt()?.takeIf { it in 0..59 } ?: return null
        // The clock app shows the alarm, so the user sees what was set.
        return IntentPlan(ACTION_SET_ALARM, extras = mapOf(EXTRA_HOUR to hour, EXTRA_MINUTES to minutes, EXTRA_SKIP_UI to false))
    }

    /** Types the number into the dialer. The user presses the call button. */
    fun dial(spec: Map<String, Any?>): IntentPlan? {
        val number = (spec["number"] as? String)?.takeIf { DIALABLE.matches(it) } ?: return null
        return IntentPlan(ACTION_DIAL, data = "tel:$number")
    }

    /** Opens the results page for the user's own words, or plays the best match when asked to. */
    fun search(spec: Map<String, Any?>): IntentPlan? {
        val query = (spec["query"] as? String)?.trim()?.takeIf { it.isNotEmpty() && it.length <= MAX_QUERY } ?: return null
        val encoded = URLEncoder.encode(query, "UTF-8")
        return when (spec["package"]) {
            YOUTUBE -> IntentPlan(if (spec["play"] == true) ACTION_PLAY else ACTION_SEARCH, extras = mapOf(EXTRA_QUERY to query), packageName = YOUTUBE)
            MAPS -> IntentPlan(ACTION_VIEW, data = "geo:0,0?q=$encoded", packageName = MAPS)
            CHROME -> IntentPlan(ACTION_VIEW, data = "https://www.google.com/search?q=$encoded", packageName = CHROME)
            PLAY_STORE -> IntentPlan(ACTION_VIEW, data = "market://search?q=$encoded", packageName = PLAY_STORE)
            else -> null
        }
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

    /** Phone makers' own settings, calendar, clock and phone apps. Some (Samsung's) do not carry the system flag. */
    private val PHONE_APPS = listOf(
        // Samsung's file manager also claims the storage page.
        "com.android.settings",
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
        "com.samsung.android.dialer",
        "com.google.android.dialer",
        "com.android.dialer",
        "com.google.android.gm",
    )
}
