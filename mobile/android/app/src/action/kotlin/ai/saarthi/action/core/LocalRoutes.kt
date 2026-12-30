package ai.saarthi.action.core

import org.json.JSONObject
import java.math.BigDecimal
import kotlin.math.abs

/** What happens next in a run that the phone decides by itself. */
internal sealed interface LocalMove {
    /** Steps planned on the screen that was just read. [key] is how the route remembers them. */
    data class Go(val key: String, val steps: List<JSONObject>, val speech: String, val caption: String = speech) : LocalMove

    data class End(val outcome: String, val reason: String, val speech: String, val chips: List<String> = emptyList()) : LocalMove
}

/** What was done so far. A step that did not happen is not in [done]. */
internal class LocalPast {
    val done = mutableListOf<String>()

    /** Why the last step did not happen, for the next move only. */
    var missed: String? = null
    var openRefused = 0

    fun count(key: String) = done.count { it == key }

    /** How many looks at the screen since anything was done. */
    val waits: Int get() = done.takeLastWhile { it == WAIT }.size

    val last: String? get() = done.lastOrNull { it != WAIT }

    companion object {
        const val WAIT = "wait"
    }
}

/**
 * The way through one task, read from the screen. Every end that says "done" rests on what the
 * phone shows or reports, never on a step having been sent. A page that is not recognised is opened
 * again, and after that the run ends honestly.
 */
internal abstract class LocalRoute(protected val language: String, protected val guide: Boolean) {
    abstract fun next(page: LocalPage, past: LocalPast): LocalMove

    /** The first step is an intent that opens a page. */
    open val opensFirst: Boolean get() = false

    /** More steps than any honest run needs. */
    open val limit: Int get() = 24

    protected fun say(words: LocalWords, x: String = "") = words.say(language, x)

    protected fun done(speech: String) = LocalMove.End("done", "local_verified", speech)

    protected fun fail(reason: String, speech: String) = LocalMove.End("failed", reason, speech)

    fun giveUp(reason: String) = fail(reason, say(if (guide) LocalWords.GUIDE_FAILED else LocalWords.FAILED))

    protected fun unsure() = fail("local_unproven", say(LocalWords.UNPROVEN))

    protected fun look() = LocalMove.Go(LocalPast.WAIT, listOf(step("wait")), "", say(LocalWords.WAIT))

    protected fun step(action: String, target: ViewElement? = null, label: String? = null) =
        JSONObject().put("action", action).also { o ->
            target?.let { o.put("element_id", it.id) }
            label?.let { o.put("label", it) }
        }

    protected fun intent(kind: String, label: String, vararg fields: Pair<String, Any>) =
        step("open_intent", label = label).put("intent", JSONObject().put("kind", kind).also { o -> fields.forEach { (k, v) -> o.put(k, v) } })

    protected fun scrollDown() =
        LocalMove.Go("scroll", listOf(step("scroll_down")), if (guide) say(LocalWords.ASK_SCROLL_DOWN) else "", if (guide) say(LocalWords.ASK_SCROLL_DOWN) else say(LocalWords.WAIT))

    protected fun mayScroll(page: LocalPage, past: LocalPast) =
        page.canScroll && past.waits > 0 && past.count("scroll") < (if (guide) GUIDE_SCROLLS else SCROLLS)

    /** The user is asked to press it; in action mode Saarthi says what it does. */
    protected fun press(key: String, target: ViewElement, name: String, doing: String): LocalMove.Go {
        // The name of a bare icon is only read by screen readers.
        val readable = name.isNotBlank() && (target.text != null || target.role == "other")
        val line = when {
            !guide -> doing
            readable -> say(LocalWords.ASK_TAP, name)
            else -> say(LocalWords.ASK_TAP_MARKED)
        }
        return LocalMove.Go(key, listOf(step("tap", target, name.ifBlank { null })), line)
    }

    protected companion object {
        const val SCROLLS = 3
        const val GUIDE_SCROLLS = 6
        const val LOOKS = 2
        const val OPENS = 3
    }
}

