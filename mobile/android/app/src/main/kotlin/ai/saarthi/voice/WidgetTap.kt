package ai.saarthi.voice

/**
 * A tap on a home screen widget. MainActivity is open to other apps, so only these fixed names are
 * ever read from an intent, never free text. The same list as lib/core/widget_tap.dart.
 */
data class WidgetTap(val action: String?, val mode: String?) {
    companion object {
        const val INTENT_ACTION = "ai.saarthi.WIDGET_TAP"
        const val EXTRA_ACTION = "widget_action"
        const val EXTRA_MODE = "widget_mode"

        const val TALK = "talk"
        const val OPEN_APP = "open_app"
        const val MESSAGE = "message"
        const val CALL = "call"
        const val EVENT = "event"
        const val GUIDE = "guide"
        const val ACTION = "action"

        private val ACTIONS = setOf(TALK, OPEN_APP, MESSAGE, CALL, EVENT)
        private val MODES = setOf(GUIDE, ACTION)

        /** Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY: opened again from the recent apps list. */
        private const val FROM_RECENT_APPS = 0x00100000

        /** Null for an ordinary launch, and when any value is not on the list. */
        fun parse(intentAction: String?, action: String?, mode: String?): WidgetTap? {
            if (intentAction != INTENT_ACTION || (action == null && mode == null)) return null
            if (action != null && action !in ACTIONS) return null
            if (mode != null && mode !in MODES) return null
            return WidgetTap(action, mode)
        }

        /** Android hands an old intent over again after a rebuild and from recent apps. */
        fun isNewTap(restored: Boolean, launchFlags: Int): Boolean =
            !restored && launchFlags and FROM_RECENT_APPS == 0
    }
}

/** The one tap that waits for the main screen: read once, and dropped after [MAX_AGE_MS]. */
object PendingWidgetTap {
    const val MAX_AGE_MS = 60_000L

    private var tap: WidgetTap? = null
    private var atMs = 0L

    @Synchronized
    fun set(next: WidgetTap, nowMs: Long = System.currentTimeMillis()) {
        tap = next
        atMs = nowMs
    }

    @Synchronized
    fun take(nowMs: Long = System.currentTimeMillis()): WidgetTap? {
        val out = tap?.takeIf { nowMs - atMs <= MAX_AGE_MS }
        tap = null
        return out
    }
}
