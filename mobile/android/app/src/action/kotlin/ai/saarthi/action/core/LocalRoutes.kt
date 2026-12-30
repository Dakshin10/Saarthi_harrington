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

/** A task that starts on one of the phone's Settings pages. */
internal abstract class SettingsRoute(language: String, guide: Boolean, private val pages: List<String>, private val pageName: String) :
    LocalRoute(language, guide) {

    protected abstract fun onPage(page: LocalPage, past: LocalPast): LocalMove?

    protected open val packages: Set<String> = setOf(SETTINGS_APP)

    final override val opensFirst get() = true

    final override fun next(page: LocalPage, past: LocalPast): LocalMove {
        chooser(page, past)?.let { return it }
        // The user could not do the last step: the page is opened afresh, and then asked once more.
        val stuck = past.missed == GuideExecutor.USER_STUCK
        if (page.app in packages && !page.keyboard && !stuck) onPage(page, past)?.let { return it }
        return open(past)
    }

    private fun open(past: LocalPast): LocalMove {
        val opens = past.count("open")
        if (opens > 0 && past.waits < LOOKS && past.missed == null) return look()
        if (opens >= OPENS || past.openRefused >= pages.size) return giveUp("local_page_not_found")
        val action = pages[past.openRefused]
        val again = opens > 0
        return LocalMove.Go(
            "open", listOf(intent("OPEN_SETTINGS", pageName, "action" to action)),
            if (again) say(LocalWords.RIGHT_PAGE) else say(LocalWords.OPEN, pageName),
        )
    }

    /** Settings on Android's own list of apps, then "Just once". Never "Always": that is the user's choice. */
    private fun chooser(page: LocalPage, past: LocalPast): LocalMove? {
        if (page.app !in CHOOSERS || !page.has(CHOOSER_TITLES)) return null
        val taps = past.count("chooser")
        val name = CHOICES.getOrNull(taps) ?: return null
        val pick = page.named(setOf(name)).singleOrNull()?.let(page::pressable)?.takeIf { it.clickable && it.enabled } ?: return null
        return press("chooser", pick, page.nameOf(pick, setOf(name)), say(LocalWords.OPEN, pageName))
    }

    private companion object {
        val CHOOSERS = setOf("android", "com.android.intentresolver")
        val CHOOSER_TITLES = setOf("complete action using", "select app", "choose an app", "open with")
        val CHOICES = listOf("settings", "just once")
    }
}

internal class ShowPageRoute(private val topic: SettingTopic, language: String, guide: Boolean) :
    SettingsRoute(language, guide, topic.pages, topic.title) {
    override val packages = topic.packages

    override fun onPage(page: LocalPage, past: LocalPast): LocalMove? {
        val titles = if (topic == SettingTopic.STORAGE && page.app == SECURITY_CENTRE) setOf("storage space") else topic.labels
        if (page.titled(titles) || (topic.untitled.isNotEmpty() && topic.untitled.all { page.has(setOf(it)) })) {
            return done(say(LocalWords.PAGE_OPEN, topic.title))
        }
        // The phone opened a larger page, on which the asked one is a row.
        if (page.app != SETTINGS_APP || past.count("open") == 0) return null
        if (past.waits == 0) return look()
        page.row(topic.labels)?.takeIf { past.count("row") < LOOKS }?.let {
            return press("row", it, page.nameOf(it, topic.labels), say(LocalWords.OPEN, topic.title))
        }
        return if (mayScroll(page, past)) scrollDown() else null
    }

    private companion object {
        const val SECURITY_CENTRE = "com.miui.securitycenter"
    }
}

/**
 * Turns one setting on or off. While the phone is still switching (Bluetooth takes a second) the
 * old position shows, and pressing again would undo what was just done: so it waits.
 */
internal class SwitchRoute(private val topic: SettingTopic, private val on: Boolean, language: String, guide: Boolean) :
    SettingsRoute(language, guide, topic.pages, topic.title) {

    override fun onPage(page: LocalPage, past: LocalPast): LocalMove? {
        val switch = page.switchOf(topic.labels)
        val row = page.writtenState(topic.labels)
        // What Android itself reports, when the page that shows it is open.
        val reported = when (topic) {
            SettingTopic.BLUETOOTH -> page.bluetoothOn
            SettingTopic.DO_NOT_DISTURB -> page.dndOn
            else -> null
        }
        val written = switch?.let { it.checked == true } ?: row?.second
        val pressed = past.count("switch")
        if (written != null) {
            if (reported != null && reported != written) return if (past.waits <= LOOKS) look() else unsure()
            if (written == on) return finished(pressed > 0)
        }
        if (switch != null) {
            val target = page.pressable(switch)
            if (!switch.enabled || !target.enabled) return fail("local_locked", say(LocalWords.LOCKED, topic.title))
            if (past.last == "switch" && past.waits <= LOOKS) return look()
            // Action presses once. The user may have pressed twice, and is asked once more.
            if (pressed >= (if (guide) 2 else 1)) return unsure()
            val name = page.nameOf(target, topic.labels).ifBlank { topic.title }
            return press("switch", target, name, say(if (on) LocalWords.TURN_ON else LocalWords.TURN_OFF, topic.title))
        }
        val way = row?.first ?: page.row(topic.labels)
        if (way != null && past.last == "row" && past.waits == 0) return look()
        if (way != null && past.count("row") < LOOKS) {
            return press("row", way, page.nameOf(way, topic.labels), say(LocalWords.OPEN, topic.title))
        }
        if (past.count("open") == 0) return null
        return if (!page.titled(topic.labels) && way == null && mayScroll(page, past)) scrollDown() else null
    }

    private fun finished(changed: Boolean) = done(
        say(
            when {
                changed -> if (on) LocalWords.NOW_ON else LocalWords.NOW_OFF
                else -> if (on) LocalWords.ALREADY_ON else LocalWords.ALREADY_OFF
            },
            topic.title,
        ),
    )
}

