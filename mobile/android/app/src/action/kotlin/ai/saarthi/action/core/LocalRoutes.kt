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

/** One step bigger or smaller. Done only when Android reports another text size. */
internal class TextSizeRoute(private val bigger: Boolean, language: String, guide: Boolean) :
    SettingsRoute(language, guide, listOf(IntentPlans.TEXT_SIZE_PAGE, IntentPlans.DISPLAY_PAGE), "Text size") {
    private var before: Double? = null

    override fun onPage(page: LocalPage, past: LocalPast): LocalMove? {
        val now = page.fontScale
        val start = before ?: now.also { before = it }
        if (now != null && start != null && (if (bigger) now > start else now < start)) {
            return done(say(if (bigger) LocalWords.TEXT_BIGGER else LocalWords.TEXT_SMALLER))
        }
        val editor = page.titled(TITLES)
        val changed = past.done.indexOfLast { it == "size" }
        if (changed >= 0) {
            // A chosen size can be a preview until its page is left.
            if (editor && past.waits > 0 && past.count("back") == 0) {
                return LocalMove.Go("back", listOf(step("back")), if (guide) say(LocalWords.ASK_BACK) else "", if (guide) say(LocalWords.ASK_BACK) else say(LocalWords.WAIT))
            }
            return if (past.waits < LOOKS) look() else unsure()
        }
        if (start == null) return if (editor && past.waits < LOOKS) look() else more(page, past)
        val button = page.named(if (bigger) UP else DOWN).singleOrNull { it.clickable }
        if (button != null) return if (button.enabled) size(button) else fail("local_at_end", say(LocalWords.TEXT_AT_END))
        if (editor) {
            val sizes = sizes(page)
            if (sizes != null) {
                val next = sizes.getOrNull(sizes.indexOfFirst { it.checked == true } + (if (bigger) 1 else -1))
                return if (next?.enabled == true) size(next) else fail("local_at_end", say(LocalWords.TEXT_AT_END))
            }
            page.shown.singleOrNull { it.role == "slider" }?.takeIf { it.enabled }?.let {
                return LocalMove.Go(
                    "size", listOf(step(if (bigger) "slider_up" else "slider_down", it, "Text size")),
                    if (guide) say(if (bigger) LocalWords.ASK_SLIDER_UP else LocalWords.ASK_SLIDER_DOWN, "Text size") else say(LocalWords.CHANGING),
                )
            }
        }
        return more(page, past)
    }

    private fun size(target: ViewElement) = press("size", target, target.label, say(LocalWords.CHANGING))

    private fun more(page: LocalPage, past: LocalPast): LocalMove? {
        if (past.count("open") == 0 || page.titled(TITLES)) return null
        page.row(TITLES)?.takeIf { past.count("row") < LOOKS }?.let {
            return press("row", it, page.nameOf(it, TITLES), say(LocalWords.OPEN, "Text size"))
        }
        return if (past.waits == 0) look() else if (mayScroll(page, past)) scrollDown() else null
    }

    /** The row of size buttons from small to big, or null when it is not one. Never read from places alone. */
    private fun sizes(page: LocalPage): List<ViewElement>? {
        val all = page.shown.filter { it.role in setOf("button", "radio") && it.clickable }.sortedBy { it.boundsNorm[0] }
        val names = all.map { (it.desc ?: it.text).orEmpty().trim().lowercase() }
        val scale = SCALES.firstOrNull { scale -> names.all { it in scale } } ?: return null
        val ranks = names.map(scale::indexOf)
        val inOneRow = all.maxOfOrNull { it.boundsNorm[1] }?.let { top -> top < all.minOf { it.boundsNorm[3] } } == true
        return all.takeIf {
            all.size >= 3 && !page.truncated && all.count { it.checked == true } == 1 && inOneRow &&
                ranks == ranks.sorted() && ranks.toSet().size == ranks.size && all.zipWithNext().all { (a, b) -> a.boundsNorm[2] <= b.boundsNorm[0] }
        }
    }

    private companion object {
        val TITLES = setOf("text size", "font size")
        val UP = setOf("increase font size", "make text bigger", "make text larger")
        val DOWN = setOf("decrease font size", "make text smaller")
        val SCALES = listOf(
            listOf("xxs", "xs", "s", "m", "l", "xl", "xxl", "xxxl"),
            listOf("smallest", "extra small", "small", "normal", "medium", "large", "extra large", "largest"),
        )
    }
}

/** Moves one slider. The phone answers DONE only when the slider's own value changed the asked way. */
internal class SliderRoute(private val what: What, private val up: Boolean, language: String, guide: Boolean) :
    SettingsRoute(language, guide, listOf(what.page), what.pageName) {
    enum class What(val page: String, val pageName: String, val names: Set<String>, val rows: Set<String>, val more: LocalWords, val less: LocalWords) {
        BRIGHTNESS(
            IntentPlans.DISPLAY_PAGE, "Display", setOf("brightness", "screen brightness", "brightness level", "display brightness"),
            setOf("brightness level", "brightness"), LocalWords.BRIGHTER, LocalWords.DIMMER,
        ),
        RING(
            "android.settings.SOUND_SETTINGS", "Sound", setOf("ringtone", "ring volume", "ring", "ringtone volume"),
            setOf("volume", "volumes"), LocalWords.LOUDER, LocalWords.QUIETER,
        ),
    }

    override fun onPage(page: LocalPage, past: LocalPast): LocalMove? {
        if (past.count("slide") > 0) return done(say(if (up) what.more else what.less))
        if (past.missed == "slider_at_end") return fail("local_at_end", say(LocalWords.AT_END))
        slider(page)?.let { slider ->
            if (!slider.enabled) return fail("local_locked", say(LocalWords.LOCKED, what.pageName))
            val name = page.nameOf(slider, what.names).ifBlank { what.pageName }
            return LocalMove.Go(
                "slide", listOf(step(if (up) "slider_up" else "slider_down", slider, name)),
                if (guide) say(if (up) LocalWords.ASK_SLIDER_UP else LocalWords.ASK_SLIDER_DOWN, name) else say(LocalWords.CHANGING),
            )
        }
        if (past.count("open") == 0) return null
        page.row(what.rows)?.takeIf { past.count("row") < LOOKS && !page.titled(what.rows) }?.let {
            return press("row", it, page.nameOf(it, what.rows), say(LocalWords.OPEN, page.nameOf(it, what.rows)))
        }
        return if (past.waits == 0) look() else if (mayScroll(page, past)) scrollDown() else null
    }

    /** By its own name, or the only one inside the row with that name. Never by its place. */
    private fun slider(page: LocalPage): ViewElement? {
        val sliders = page.shown.filter { it.role == "slider" }
        sliders.filter { s -> page.names(s).any { it in what.names } }.let { if (it.isNotEmpty()) return it.singleOrNull() }
        val rows = page.named(what.names).filter { it.role != "slider" }.map(page::pressable)
        return sliders.singleOrNull { s ->
            val middle = (s.boundsNorm[1] + s.boundsNorm[3]) / 2
            rows.any { it.id == s.clickableAncestorId || (it.clickable && middle in it.boundsNorm[1]..it.boundsNorm[3]) }
        }
    }
}

/** Action switches the torch, in Guide the user does. Both are DONE only when the phone reports the state. */
internal class TorchRoute(private val on: Boolean, language: String, guide: Boolean) : LocalRoute(language, guide) {
    override fun next(page: LocalPage, past: LocalPast): LocalMove = when {
        past.count("torch") > 0 -> done(say(if (on) LocalWords.NOW_ON else LocalWords.NOW_OFF, NAME))
        past.missed != null -> giveUp("local_torch_not_confirmed")
        else -> LocalMove.Go(
            "torch", listOf(intent(if (guide) "WAIT_TORCH" else "SET_TORCH", NAME, "on" to on)),
            if (guide) say(LocalWords.ASK_TORCH) else say(if (on) LocalWords.TURN_ON else LocalWords.TURN_OFF, NAME),
        )
    }

    private companion object {
        const val NAME = "Torch"
    }
}

/** A missing detail is asked for; the answer starts the same request again. */
internal class AlarmDetailRoute(private val missing: LocalTask.AlarmDetail.Missing, language: String, guide: Boolean) : LocalRoute(language, guide) {
    override fun next(page: LocalPage, past: LocalPast): LocalMove = if (missing == LocalTask.AlarmDetail.Missing.TIME) {
        LocalMove.End("ask_user", NEEDS_DETAIL, say(LocalWords.WHICH_TIME), LocalWords.TIMES)
    } else {
        LocalMove.End("ask_user", NEEDS_DETAIL, say(LocalWords.WHICH_HALF), LocalWords.halves(language))
    }

    private companion object {
        /** The app adds the plain answer to the request. */
        const val NEEDS_DETAIL = "intent_needs_detail"
    }
}

/**
 * Action hands the time to the phone's clock. In Guide the user makes the alarm in the Clock app.
 * Done only when the list shows an alarm for this time that is on.
 */
internal class AlarmRoute(private val hour: Int, private val minute: Int, language: String, guide: Boolean) : LocalRoute(language, guide) {
    private val spoken = "%d:%02d %s".format(java.util.Locale.ROOT, if (hour % 12 == 0) 12 else hour % 12, minute, if (hour < 12) "am" else "pm")

    override val opensFirst get() = !guide

    override fun next(page: LocalPage, past: LocalPast): LocalMove {
        val clock = page.app in CLOCKS && !page.keyboard
        if (clock && (guide || past.count("alarm") > 0) && alarmIsOn(page)) return done(say(LocalWords.ALARM_ON, spoken))
        return if (guide) guided(page, past, clock) else handedOver(page, past, clock)
    }

    private fun handedOver(page: LocalPage, past: LocalPast, clock: Boolean): LocalMove {
        if (past.count("alarm") == 0) {
            if (past.missed != null) return giveUp("local_alarm_refused")
            return LocalMove.Go("alarm", listOf(intent("SET_ALARM", "Alarm", "hour" to hour, "minutes" to minute)), say(LocalWords.SET_ALARM))
        }
        if (past.waits < LOOKS) return look()
        if (clock && mayScroll(page, past)) return scrollDown()
        return fail("local_unproven", say(LocalWords.ALARM_UNSURE, spoken))
    }

    private fun guided(page: LocalPage, past: LocalPast, clock: Boolean): LocalMove {
        if (!clock) {
            if (past.count("open") > 0 && past.waits < LOOKS && past.missed == null) return look()
            if (past.count("open") >= LOOKS || past.openRefused > 0) return giveUp("local_page_not_found")
            return LocalMove.Go("open", listOf(step("open_app", label = "Clock").put("package", CLOCKS.first())), say(LocalWords.OPEN, "Clock"))
        }
        val wheels = wheels(page)
        val save = page.named(SAVE).singleOrNull { it.clickable && !it.inList && it.enabled }
        if (wheels != null && save != null) {
            wheels.firstOrNull { (wheel, want) -> !shows(wheel, want) }?.let { (wheel, want) ->
                return LocalMove.Go("wheel", listOf(step("wheel", wheel, wheel.label).put("text", want)), say(LocalWords.WHEEL, want))
            }
            return press("save", save, save.label, "")
        }
        if (save != null && page.named(CANCEL).isNotEmpty()) {
            if (past.waits == 0) return look()
            return LocalMove.Go("save", listOf(step("tap", save, save.label)), say(LocalWords.TIME_AND_SAVE, spoken))
        }
        if (past.count("save") > 0) {
            if (past.waits < LOOKS) return look()
            if (mayScroll(page, past)) return scrollDown()
            return fail("local_unproven", say(LocalWords.ALARM_UNSURE, spoken))
        }
        val add = page.named(ADD).singleOrNull { it.clickable && it.enabled }
        if (add != null && past.count("add") < OPENS) return press("add", add, add.label, "")
        val tab = page.named(TAB).filter { it.boundsNorm[1] > TAB_TOP || it.boundsNorm[3] < 1 - TAB_TOP }
            .map(page::pressable).filter { it.clickable }.distinctBy { it.id }.singleOrNull()
        if (tab != null && past.waits > 0 && past.count("tab") < LOOKS) return press("tab", tab, page.nameOf(tab, TAB), "")
        return if (past.waits < LOOKS) look() else giveUp("local_page_not_found")
    }

    /** One row says this time and its switch is on. "6:00" beside "pm" is another time. */
    private fun alarmIsOn(page: LocalPage): Boolean {
        if (page.named(CANCEL).isNotEmpty() || page.named(SAVE).isNotEmpty()) return false
        return page.shown.any { e ->
            if (e.role == "edit_text") return@any false
            val row = page.pressable(e)
            val texts = page.shown.filter { it.id == row.id || (row.clickable && it.clickableAncestorId == row.id) || it.id == e.id }.flatMap(page::names)
            val time = e.label.lowercase().replace(" ", "").let(TIME::matchEntire) ?: return@any false
            val halves = (texts + time.groupValues[3]).mapNotNull { HALVES[it.replace(".", "")] }.toSet()
            val said = time.groupValues[1].toInt()
            if (time.groupValues[2].toInt() != minute || halves.size > 1) return@any false
            val at = if (halves.isEmpty()) said else said % 12 + (if (halves.single()) 12 else 0)
            // The switch may be a control of its own: then it stands in this row and no other.
            val switches = page.shown.filter { s ->
                val middle = (s.boundsNorm[1] + s.boundsNorm[3]) / 2
                s.role in setOf("switch", "checkbox") && (s.id == row.id || (row.clickable && s.clickableAncestorId == row.id) || middle in row.boundsNorm[1]..row.boundsNorm[3])
            }
            at == hour && switches.singleOrNull()?.checked == true
        }
    }

    /** Hour, minute and am/pm on a page where they are turned like wheels, each with what it should show. */
    private fun wheels(page: LocalPage): List<Pair<ViewElement, String>>? {
        val all = page.shown.filter { it.scrollable && !it.inList && it.label.length in 1..2 }.sortedBy { it.boundsNorm[0] }
        val numbers = all.filter { it.label.toIntOrNull() != null }
        val halves = all.filter { it.label.lowercase() in HALVES }
        if (numbers.size != 2 || halves.size > 1 || all.size != numbers.size + halves.size) return null
        val first = all.first().boundsNorm
        if (all.any { abs(it.boundsNorm[1] - first[1]) > SAME_LINE }) return null
        val half = halves.singleOrNull()
        val hours = if (half == null) "%02d".format(java.util.Locale.ROOT, hour) else (if (hour % 12 == 0) 12 else hour % 12).toString()
        return listOfNotNull(
            half?.let { it to if (hour < 12) "AM" else "PM" }, numbers[0] to hours,
            numbers[1] to "%02d".format(java.util.Locale.ROOT, minute),
        )
    }

    companion object {
        private val CLOCKS = PhoneApps.candidates("com.google.android.deskclock")
        private val ADD = setOf("add alarm", "add", "new alarm", "create alarm", "add an alarm", "+")
        private val SAVE = setOf("confirm", "save", "ok", "done")
        private val CANCEL = setOf("cancel", "discard")
        private val TAB = setOf("alarm", "alarms")
        private val HALVES = mapOf("am" to false, "pm" to true)
        private val TIME = Regex("""(\d{1,2})[.\:](\d{2})(am|pm|a\.m\.|p\.m\.)?""")
        private const val TAB_TOP = 0.85f
        private const val SAME_LINE = 0.02f

        /** The wheel shows this value, whatever it puts before it ("06"). */
        fun shows(wheel: ViewElement, want: String): Boolean {
            val shown = wheel.label
            return shown.equals(want, ignoreCase = true) || (want.toIntOrNull() != null && shown.toIntOrNull() == want.toIntOrNull())
        }
    }
}

/** The keys come from the user's own words. Done only when the display shows the right answer. */
internal class SumRoute(private val keys: List<String>, language: String, guide: Boolean) : LocalRoute(language, guide) {
    /** How many keys are pressed. A wrong key starts the sum again. */
    private var pressed = 0
    private var counted = 0
    private var restarts = 0

    override val limit: Int get() = 60

    override fun next(page: LocalPage, past: LocalPast): LocalMove {
        pressed += past.done.drop(counted).count { it == "key" }
        counted = past.done.size
        if (page.app !in CALCULATORS || page.keyboard) {
            if (past.count("open") > 0 && past.waits < LOOKS && past.missed == null) return look()
            if (past.count("open") >= LOOKS || past.openRefused > 0) return giveUp("local_page_not_found")
            pressed = 0
            return LocalMove.Go("open", listOf(step("open_app", label = "Calculator").put("package", CALCULATORS.first())), say(LocalWords.OPEN, "Calculator"))
        }
        val again = past.missed == GuideExecutor.USER_TAPPED_OTHER && pressed > 0
        if (again && !restart()) return giveUp("local_wrong_keys")
        if (pressed >= keys.size) {
            val (text, value) = display(page) ?: return if (past.waits < LOOKS) look() else unsure()
            if (isAnswer(text, value)) return done(say(LocalWords.ANSWER, text))
            if (past.waits < LOOKS) return look()
            if (!guide || !restart()) return unsure()
        }
        val steps = keys.drop(pressed).take(if (guide) 1 else ActionWire.MAX_CHUNK).map { key ->
            val el = key(key, page) ?: return if (past.waits < LOOKS) look() else giveUp("local_key_not_found")
            step("tap", el, el.label)
        }
        val name = keys[pressed].takeIf { it != "C" }
        val line = when {
            !guide -> say(LocalWords.SUM_NOW)
            restarts > 0 && pressed == 0 -> say(LocalWords.SUM_AGAIN)
            name == null -> say(LocalWords.ASK_TAP_MARKED)
            else -> say(LocalWords.ASK_TAP, name)
        }
        // A voice may pass over "×" in silence.
        val spoken = if (guide && name != null && !name[0].isDigit()) say(LocalWords.ASK_TAP_MARKED) else line
        return LocalMove.Go("key", steps, spoken, line)
    }

    private fun restart(): Boolean {
        pressed = 0
        return ++restarts <= LOOKS
    }

    private fun key(key: String, page: LocalPage): ViewElement? {
        val names = NAMES[key] ?: setOf(key)
        return page.shown.singleOrNull { it.clickable && it.enabled && it.role != "edit_text" && page.names(it).any { n -> n in names } }
    }

    /** The lowest line above the keys that is only a number: the result, not an older one above it. */
    private fun display(page: LocalPage): Pair<String, BigDecimal>? {
        val keysTop = page.shown.filter { it.clickable && it.label.length == 1 && it.label[0].isDigit() }.minOfOrNull { it.boundsNorm[1] } ?: return null
        return page.shown.filter { it.boundsNorm[3] <= keysTop + EDGE }.mapNotNull { e ->
            val number = RESULT.matchEntire(e.label.replace(",", "").replace(" ", ""))?.groupValues?.get(1) ?: return@mapNotNull null
            Triple(e.boundsNorm[1], number, BigDecimal(number.replace('−', '-')))
        }.maxByOrNull { it.first }?.let { it.second to it.third }
    }

    private fun isAnswer(text: String, value: BigDecimal): Boolean {
        val answer = LocalTasks.workedOut(keys) ?: return false
        val decimals = text.substringAfter('.', "").length
        return (value - answer).abs().movePointRight(decimals) < BigDecimal.ONE
    }

    private companion object {
        const val EDGE = 0.01f
        val CALCULATORS = PhoneApps.candidates("com.google.android.calculator")
        val RESULT = Regex("""=?([-−]?\d+(?:\.\d+)?)""")
        val NAMES = mapOf(
            "×" to setOf("×", "x", "*", "multiplication", "multiply", "times"),
            "÷" to setOf("÷", "/", "division", "divide", "divided by"),
            "+" to setOf("+", "plus", "add"),
            "−" to setOf("−", "-", "–", "minus", "subtract"),
            "." to setOf(".", "point", "decimal point", "dot"),
            "=" to setOf("=", "equals", "equal", "calculation"),
            "C" to setOf("c", "ac", "clear", "all clear"),
        )
    }
}
