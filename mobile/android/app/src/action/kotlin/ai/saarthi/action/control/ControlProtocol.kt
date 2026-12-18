// Adapted from freefall (MIT), Copyright (c) 2026 Ivan Malison
// https://github.com/colonelpanic8/freefall : ShizukuPrimitives.kt and ShizukuControlUserService.kt
// Rewritten on org.json; the command set is trimmed to what Saarthi needs.
package ai.saarthi.action.control

import ai.saarthi.action.core.Outcome
import org.json.JSONException
import org.json.JSONObject

/**
 * The fixed command set between the app and the Shizuku helper, plus the pure rules around it
 * (validation, gesture paths, failure classification). No Android types, so it is unit-tested.
 */
object ControlProtocol {
    const val TAP = "tap"
    const val LONG_PRESS = "long_press"
    const val SWIPE = "swipe"
    const val GLOBAL = "global"
    const val KEY = "keyboard/key"
    const val INPUT = "keyboard/input"

    const val TAP_MILLIS = 50L
    const val LONG_PRESS_MILLIS = 650L
    const val FRAME_MILLIS = 16L
    const val MAX_GESTURE_MILLIS = 2_000L
    const val MAX_TIMEOUT_MILLIS = 30_000L
    const val MAX_TEXT_CHARS = 300

    /** GLOBAL_ACTION_BACK (1) and GLOBAL_ACTION_HOME (2) only: no recents, no notification shade. */
    val ALLOWED_GLOBALS = setOf(1, 2)

    /** KEYCODE_ENTER, KEYCODE_TAB, KEYCODE_DEL. */
    val ALLOWED_KEYS = setOf(66, 61, 67)

    /**
     * A primitive that failed. [dispatched]: some input may already have reached the screen.
     * [recoverable]: reconnecting UiAutomation might help.
     */
    class Failure(detail: String, val dispatched: Boolean = false, val recoverable: Boolean = true) : Exception(detail)

    /** Null when the command is well formed, otherwise the reason. */
    fun validate(method: String, params: JSONObject): String? = try {
        when (method) {
            TAP, LONG_PRESS -> {
                coord(params, "x")
                coord(params, "y")
                null
            }
            SWIPE -> {
                listOf("startX", "startY", "endX", "endY").forEach { coord(params, it) }
                val d = params.getLong("duration")
                if (d !in 1..MAX_GESTURE_MILLIS) "bad_duration" else null
            }
            GLOBAL -> if (params.getInt("action") in ALLOWED_GLOBALS) null else "global_not_allowed"
            KEY -> if (params.getInt("key_code") in ALLOWED_KEYS) null else "key_not_allowed"
            INPUT -> {
                val text = params.getString("text")
                if (text.isEmpty() || text.length > MAX_TEXT_CHARS) "bad_text" else null
            }
            else -> "unsupported_command"
        }
    } catch (_: JSONException) {
        "bad_params"
    }

    private fun coord(params: JSONObject, key: String): Int {
        val v = params.getInt(key)
        if (v < 0 || v > 20_000) throw JSONException("coordinate out of range")
        return v
    }

    /** Timed points for a one-finger stroke: (millis after down, x, y). Last point is the lift. */
    fun strokePath(startX: Int, startY: Int, endX: Int, endY: Int, durationMillis: Long): List<Triple<Long, Float, Float>> {
        val steps = (durationMillis / FRAME_MILLIS).coerceAtLeast(1)
        return (1..steps).map { step ->
            val f = step.toFloat() / steps
            Triple(durationMillis * step / steps, startX + (endX - startX) * f, startY + (endY - startY) * f)
        }
    }

    private fun isInvalidCommandError(error: Exception): Boolean =
        error is IllegalArgumentException || error is NoSuchElementException || error is JSONException

    /** Drop the UiAutomation connection after this error? */
    fun shouldReleaseAutomation(error: Exception): Boolean = when {
        error is Failure -> error.recoverable
        isInvalidCommandError(error) -> false
        else -> true
    }

    /** Retry once on a fresh connection? Never when input may already have been delivered. */
    fun canRetryAfterReconnect(error: Exception): Boolean = when {
        error is Failure -> !error.dispatched && error.recoverable
        isInvalidCommandError(error) -> false
        else -> true
    }

    fun encodeFailure(error: Exception, maxDetailChars: Int = 300): JSONObject {
        val dispatched = (error as? Failure)?.dispatched ?: false
        val recoverable = when {
            error is Failure -> error.recoverable
            isInvalidCommandError(error) -> false
            else -> true
        }
        val detail = error.message?.trim()?.takeIf { it.isNotEmpty() } ?: error.javaClass.simpleName
        return JSONObject()
            .put("ok", false)
            .put("reason", if (isInvalidCommandError(error)) "invalid" else "error")
            .put("detail", detail.take(maxDetailChars))
            .put("dispatched", dispatched)
            .put("recoverable", recoverable)
    }

    /**
     * The executor outcome for a helper reply. No reply, or a failure after input was dispatched,
     * is UNKNOWN: the input may have happened, so the run stops.
     */
    fun outcomeOf(reply: JSONObject?): Outcome = when {
        reply == null -> Outcome.UNKNOWN
        reply.optBoolean("ok", false) -> Outcome.DONE
        reply.optBoolean("dispatched", false) -> Outcome.UNKNOWN
        reply.optString("reason") == "invalid" -> Outcome.INVALID
        else -> Outcome.REFUSED
    }
}
