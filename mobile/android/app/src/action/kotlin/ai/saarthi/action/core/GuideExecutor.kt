package ai.saarthi.action.core

import ai.saarthi.mode.UserEvent
import ai.saarthi.resolve.ClickAttributor
import kotlin.math.abs

/** What a step is about: [ActionExecutor] calls alone carry only a point. */
data class Aim(
    val action: StepAction,
    /** The control, with its bounds and label; null for a scroll or a way back. */
    val element: ViewElement?,
    /** The screen the step was checked on. */
    val view: SnapshotView,
    /** Send, Save, Delete and the like: the user is told to check first. */
    val warning: Boolean = false,
)

/** Shows the user where to act. Draws and speaks only. */
interface GuidePointer {
    fun ring(aim: Aim)

    fun clear()

    /** The user has not acted for a while: say the instruction again. */
    fun hint()

    /** Still nothing: say it again and offer another way ([GuideExecutor.anotherWay]). */
    fun stuck() = hint()
}

/** In guide mode only an app or a Settings page is opened. The rest would do the task for the user. */
class GuideLauncher(private val inner: IntentLauncher) : IntentLauncher {
    override fun openApp(packageName: String): Boolean = inner.openApp(packageName)

    override fun openIntent(spec: Map<String, Any?>): Boolean = spec["kind"] == "OPEN_SETTINGS" && inner.openIntent(spec)
}

/**
 * Guide mode on the action loop: every "input" is a request to the user.
 *
 * It never taps, types, swipes or presses keys. [hands] is asked only what the screen is, whether
 * the phone may be read, and to go Home when a run starts inside Saarthi ([leaveSaarthi]).
 *
 * A step ends when the user did it (DONE), or did something else (INVALID with [USER_TAPPED_OTHER]:
 * the server plans again on the new screen). There is no time limit. The instruction is repeated
 * once after [HINT_MS]. Offer another way once and then wait quietly.
 */
class GuideExecutor(
    private val hands: ActionExecutor,
    private val screen: ScreenSource,
    private val pointer: GuidePointer,
    private val scheduler: Scheduler,
    private val torch: TorchWatch = TorchWatch.NONE,
) : ActionExecutor {
    private enum class Kind { TAP, TYPE, SCROLL, LEAVE, SLIDE, TORCH, WHEEL }

    private class Wait(val kind: Kind, var aim: Aim, val words: String, val done: (Outcome) -> Unit) {
        var scrolled = false
        var changedLooks = 0
        var hints = 0
        var covered = false

        /** Typing: what the fields held at first and at the last look, and for how many looks. */
        var fieldsAtFirst: List<String>? = null
        var fieldsLast: List<String> = emptyList()
        var restingLooks = 0

        /** Slider: the way it must go, where it stood at first and at the last look. Torch: on or off. */
        var up = true
        var from = 0f
        var last = 0f
        val timers = mutableMapOf<String, () -> Unit>()
    }

    private var aim: Aim? = null
    private var wait: Wait? = null

    override var reason: String? = null
        private set

    override val screenWidth: Int get() = hands.screenWidth
    override val screenHeight: Int get() = hands.screenHeight

    override fun canControl(): Boolean = hands.canControl()

    override fun leaveSaarthi(done: (Outcome) -> Unit) = hands.globalHome(done)

    override fun hasMoreBelow(): Boolean = hands.hasMoreBelow()

    override fun aim(aim: Aim) {
        this.aim = aim
    }

    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) {
        // Before typing the core taps the field; the user is asked for both at once in typeText.
        if (aim?.action == StepAction.TYPE_TEXT) done(Outcome.DONE) else ask(Kind.TAP, done)
    }

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) = ask(Kind.TAP, done)

    override fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, done: (Outcome) -> Unit) {
        // The finger moves up to see what is further down.
        if (hands.canScroll(down = y1 > y2)) ask(Kind.SCROLL, done) else refuse(CANNOT_SCROLL, Outcome.INVALID, done)
    }

    override fun slide(slider: ViewElement, up: Boolean, done: (Outcome) -> Unit) {
        val now = hands.sliderValue(slider)
        when {
            now == null -> refuse("slider_not_found", Outcome.REFUSED, done)
            (if (up) 1f - now else now) < SLID -> refuse("slider_at_end", Outcome.REFUSED, done)
            else -> ask(Kind.SLIDE, done) {
                it.up = up
                it.from = now
                it.last = now
            }
        }
    }

    override fun awaitTorch(on: Boolean, done: (Outcome) -> Unit) {
        torch.begin()
        ask(Kind.TORCH, done) { it.up = on }
        wait?.let(::pointAtTorch)
    }

    override fun awaitWheel(wheel: ViewElement, want: String, done: (Outcome) -> Unit) = ask(Kind.WHEEL, done, want)

    private fun refuse(why: String, outcome: Outcome, done: (Outcome) -> Unit) {
        reason = why
        done(outcome)
    }

    override fun typeText(text: String, done: (Outcome) -> Unit) = ask(Kind.TYPE, done, text)

    override fun globalBack(done: (Outcome) -> Unit) = ask(Kind.LEAVE, done)

    override fun globalHome(done: (Outcome) -> Unit) = ask(Kind.LEAVE, done)

    override fun key(key: ActionKey, done: (Outcome) -> Unit) = done(Outcome.REFUSED)

    override fun releaseAll() {
        wait?.timers?.values?.forEach { it() }
        wait = null
        aim = null
        torch.end()
        pointer.clear()
    }

    private fun ask(kind: Kind, done: (Outcome) -> Unit, words: String = "", set: (Wait) -> Unit = {}) {
        val target = aim
        reason = null
        if (target == null) {
            done(Outcome.INVALID)
            return
        }
        val w = Wait(kind, target, plain(words), done).also(set)
        wait = w
        if (target.element != null && !coveredNow(w)) pointer.ring(target)
        hintLater(w)
        repeat(w, "look", LOOK_MS) { look(w) }
    }

    private fun hintLater(w: Wait) {
        w.timers["hint"] = scheduler.post(HINT_MS) {
            if (wait !== w) return@post
            // Not over the lock screen or Saarthi itself: the user is not at the step then.
            val there = canControl() && !w.covered
            if (there) w.hints++
            if (w.hints < STUCK_AFTER) hintLater(w)
            if (!there) return@post
            if (w.hints == STUCK_AFTER) pointer.stuck() else pointer.hint()
        }
    }

    /** The user cannot do this step: the server is asked for another one. */
    fun anotherWay() {
        wait?.let { end(it, Outcome.INVALID, USER_STUCK) }
    }

    private fun repeat(w: Wait, name: String, everyMs: Long, block: () -> Unit) {
        w.timers[name] = scheduler.post(everyMs) {
            if (wait !== w) return@post
            repeat(w, name, everyMs, block)
            block()
        }
    }

    private fun end(w: Wait, outcome: Outcome, why: String? = null) {
        if (wait !== w) return
        w.timers.values.forEach { it() }
        wait = null
        aim = null
        reason = why
        torch.end()
        pointer.clear()
        w.done(outcome)
    }

    // --- what the user does ---------------------------------------------------------------

    fun onUserEvent(event: UserEvent) {
        val w = wait ?: return
        when (event) {
            is UserEvent.Clicked -> onClick(w, event.source)
            is UserEvent.Typed -> if (w.kind == Kind.TYPE && TypedWords.hold(w.words, event.text)) end(w, Outcome.DONE)
            UserEvent.Scrolled -> w.scrolled = true
        }
    }

    private fun onClick(w: Wait, source: ClickAttributor.ClickSource) {
        // While typing, clicks are on the field or a suggestion; going back is often a click itself.
        // A slider and the torch are read directly.
        if (w.kind != Kind.TAP && w.kind != Kind.SCROLL) return
        val el = w.aim.element
        if (el != null && el.id == ActionCommandMapper.SPOT_ID && centerInside(el.boundsNorm, source.boundsNorm.orEmpty())) {
            end(w, Outcome.DONE) // the control under the bare place, whatever its size
            return
        }
        if (el != null && centerInside(source.boundsNorm, el.boundsNorm)) {
            end(w, Outcome.DONE)
            return
        }
        val label = listOfNotNull(el?.label?.ifBlank { null })
        val target = el?.let { ClickAttributor.TargetRef(null, label, it.boundsNorm, label) }
        when (ClickAttributor.attribute(source, target)) {
            ClickAttributor.Attribution.TapTarget -> end(w, Outcome.DONE)
            is ClickAttributor.Attribution.TapOther -> end(w, Outcome.INVALID, USER_TAPPED_OTHER)
            ClickAttributor.Attribution.None -> Unit
        }
    }

    /** Whatever part of the ringed control reported the click. */
    private fun centerInside(clicked: List<Float>?, target: List<Float>): Boolean {
        if (clicked == null || clicked.size != 4 || target.size != 4) return false
        val x = (clicked[0] + clicked[2]) / 2
        val y = (clicked[1] + clicked[3]) / 2
        val wider = clicked[2] - clicked[0] > target[2] - target[0] + SLACK || clicked[3] - clicked[1] > target[3] - target[1] + SLACK
        return !wider && x in target[0]..target[2] && y in target[1]..target[3]
    }

    // --- what the screen shows, for apps that report no clicks ----------------------------

    private fun look(w: Wait) {
        if (w.kind == Kind.TORCH) {
            lookAtTorch(w)
            return
        }
        val now = if (canControl()) screen.capture() else null
        if (now == null || now.sensitive) {
            hide(w)
            if (now?.sensitive == true) end(w, Outcome.REFUSED, "sensitive_screen")
            return
        }
        if (w.kind == Kind.SLIDE) {
            lookAtSlider(w, now)
            return
        }
        if (w.kind == Kind.WHEEL) {
            lookAtWheel(w, now)
            return
        }
        val el = w.aim.element
        if (el != null) {
            val live = SnapshotFreshness.reidentify(el, now, w.aim.view)
            val same = now.packageName == w.aim.view.packageName &&
                (live?.enabled == true || (w.aim.warning && now.signature == w.aim.view.signature))
            if (!same) hide(w) else {
                if (live != null && el.boundsNorm != live.boundsNorm) {
                    hide(w)
                    w.aim = w.aim.copy(element = el.copy(boundsNorm = live.boundsNorm))
                }
                if (coveredNow(w)) return
            }
        }
        if (w.kind == Kind.TYPE && typedSomethingElse(w, now)) {
            end(w, Outcome.INVALID, TYPED_OTHER)
            return
        }
        val changed = when (w.kind) {
            Kind.TAP -> targetReacted(w.aim, now)
            Kind.TYPE -> now.elements.none { it.isEditable } && kept(w.aim.view, now) < MOSTLY_NEW
            Kind.SCROLL -> moved(w.aim.view, now) > (if (w.scrolled) 0f else MOVED)
            Kind.LEAVE -> now.packageName != w.aim.view.packageName || kept(w.aim.view, now) < HALF
            Kind.SLIDE, Kind.TORCH, Kind.WHEEL -> false
        }
        if ((w.kind == Kind.TYPE && fieldHolds(w, now)) || (w.kind == Kind.TAP && switched(w.aim, now))) {
            end(w, Outcome.DONE)
            return
        }
        if (w.kind == Kind.TAP && !changed && !w.covered) w.scrolled = false
        // Twice in a row: a page that is still being drawn is not an answer yet.
        w.changedLooks = if (changed) w.changedLooks + 1 else 0
        if (w.changedLooks < STEADY_LOOKS) return
        // Another app in front without a click may be a phone call: nobody saw the control pressed.
        val otherApp = now.packageName != w.aim.view.packageName
        val elsewhere = when (w.kind) {
            Kind.TAP -> otherApp || w.scrolled
            Kind.TYPE -> true
            Kind.SCROLL -> otherApp
            Kind.LEAVE, Kind.SLIDE, Kind.TORCH, Kind.WHEEL -> false
        }
        if (elsewhere) end(w, Outcome.INVALID, USER_TAPPED_OTHER) else end(w, Outcome.DONE)
    }

    private fun hide(w: Wait) {
        if (!w.covered && w.aim.element != null) pointer.clear()
        w.covered = true
    }

    /** A notification lies over the control: no ring there until it is gone, or it would be pressed. */
    private fun coveredNow(w: Wait): Boolean {
        val b = w.aim.element?.boundsNorm ?: return false
        val covered = hands.coveredAt((b[0] + b[2]) / 2 * screenWidth, (b[1] + b[3]) / 2 * screenHeight)
        if (covered != w.covered) {
            w.covered = covered
            if (covered) pointer.clear() else pointer.ring(w.aim)
        }
        return covered
    }

    /** Done when the slider's own value went the asked way and the finger rests. */
    private fun lookAtSlider(w: Wait, now: SnapshotView) {
        val value = w.aim.element?.takeIf { now.packageName == w.aim.view.packageName }?.let(hands::sliderValue)
        if (value == null) {
            // Twice in a row: the page may only be redrawing.
            if (++w.changedLooks >= STEADY_LOOKS) end(w, Outcome.INVALID, USER_TAPPED_OTHER)
            return
        }
        w.changedLooks = 0
        val slid = if (w.up) value - w.from else w.from - value
        val resting = abs(value - w.last) < SLID / 2
        w.last = value
        if (slid >= SLID && resting) end(w, Outcome.DONE)
    }

    /** Done when the wheel rests on the asked value. Its name changes while it turns, its place does not. */
    private fun lookAtWheel(w: Wait, now: SnapshotView) {
        val el = w.aim.element
        val wheel = now.elements.firstOrNull {
            el != null && now.packageName == w.aim.view.packageName && it.visible && it.role == el.role &&
                SnapshotFreshness.samePlace(it.boundsNorm, el.boundsNorm)
        }
        if (wheel == null) {
            if (++w.changedLooks >= STEADY_LOOKS) end(w, Outcome.INVALID, USER_TAPPED_OTHER)
            return
        }
        w.changedLooks = 0
        if (coveredNow(w)) return
        w.restingLooks = if (AlarmRoute.shows(wheel, w.words)) w.restingLooks + 1 else 0
        if (w.restingLooks >= STEADY_LOOKS) end(w, Outcome.DONE)
    }

    private fun lookAtTorch(w: Wait) {
        if (torch.isOn() == w.up) end(w, Outcome.DONE) else pointAtTorch(w)
    }

    /** At the corner the panel comes from, and at the torch button once the panel is open. */
    private fun pointAtTorch(w: Wait) {
        val button = torch.button()
        if (button == null && hands.userIsInSaarthi()) {
            // The user came back to ask something else: nothing may lie over Saarthi's own page.
            hide(w)
            return
        }
        val place = button ?: TorchWatch.CORNER
        if (!w.covered && w.aim.element?.boundsNorm == place) return
        w.covered = false
        val spot = ViewElement("torch", "button", null, null, clickable = true, visible = true, boundsNorm = place, clickableAncestorId = null)
        w.aim = w.aim.copy(element = spot)
        pointer.ring(w.aim)
    }

    /** The control itself changed its state: only a press on it does that, however the page moved. */
    private fun switched(aim: Aim, now: SnapshotView): Boolean {
        val el = aim.element ?: return false
        if (now.packageName == aim.view.packageName && isSelectedNow(el, now)) return true
        if (now.packageName != aim.view.packageName) return false
        if (el.checked == null) {
            // Android often makes only the containing row clickable. Its checkbox
            // owns the state. Require the same unique row and exactly one child.
            val target = SnapshotFreshness.reidentify(el, now, aim.view) ?: return false
            fun child(page: SnapshotView, row: ViewElement): ViewElement? =
                page.elements.singleOrNull {
                    it.visible && it.role in setOf("switch", "checkbox") &&
                        it.clickableAncestorId == row.id && it.checked != null
                }
            val old = child(aim.view, el) ?: return false
            val fresh = child(now, target) ?: return false
            return old.role == fresh.role && old.checked != fresh.checked
        }
        val same = SnapshotFreshness.reidentify(el, now, aim.view) ?: return false
        return same.checked != null && same.checked != el.checked
    }

    /** Some apps say the state in the name: "Auto ride. Not selected." becomes "Auto ride. Selected." */
    private fun isSelectedNow(el: ViewElement, now: SnapshotView): Boolean {
        if (!NOT_SELECTED.containsMatchIn(el.label)) return false
        val chosen = NOT_SELECTED.replace(el.label, "selected")
        return now.elements.any { it.visible && it.role == el.role && it.label.equals(chosen, ignoreCase = true) }
    }

    /** The control is gone, was switched, or another page is showing. */
    private fun targetReacted(aim: Aim, now: SnapshotView): Boolean {
        val el = aim.element ?: return false
        if (now.packageName != aim.view.packageName) return true
        if (el.id == ActionCommandMapper.SPOT_ID) {
            // Nothing on the page stands for a bare place: only another page shows that it was pressed.
            return if (labels(aim.view).isEmpty()) now.signature != aim.view.signature else kept(aim.view, now) < MOSTLY_NEW
        }
        val same = SnapshotFreshness.reidentify(el, now, aim.view)
        if (same != null && same.checked != el.checked) return true
        val inPlace = now.elements.any { it.visible && it.role == el.role && SnapshotFreshness.samePlace(it.boundsNorm, el.boundsNorm) }
        return (same == null && !inPlace) || kept(aim.view, now) < MOSTLY_NEW
    }

    /** Share of the old labels that are still on the screen. */
    private fun kept(before: SnapshotView, now: SnapshotView): Float = share(labels(before), labels(now))

    private fun labels(v: SnapshotView) = v.elements.filter { it.visible && it.label.isNotEmpty() }.map { it.label }.toSet()

    /** Share of the old labels that are no longer where they were. */
    private fun moved(before: SnapshotView, now: SnapshotView): Float = 1f - share(places(before), places(now))

    private fun places(v: SnapshotView) = v.elements.filter { it.visible && it.label.isNotEmpty() }
        .map { it.label to (it.boundsNorm[1] * PLACES).toInt() }.toSet()

    private fun <T> share(old: Set<T>, now: Set<T>): Float = if (old.isEmpty()) 1f else old.count { it in now } / old.size.toFloat()

    // --- typing ---------------------------------------------------------------------------

    private fun plain(s: String) = s.lowercase().split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ")

    /**
     * The field that was asked for shows the words, or the app tells the keyboard so (Zomato's field
     * hides its text). Another field counts only when the words are new in it: an app may swap the
     * field for a larger one, but a form that held the words before proves nothing.
     */
    private fun fieldHolds(w: Wait, now: SnapshotView): Boolean {
        val asked = w.aim.element
        val before = w.aim.view.elements.filter { it.isEditable }.map { it.label }
        return now.elements.any {
            it.isEditable && it.visible && TypedWords.hold(w.words, it.label) &&
                (it.label !in before || (asked != null && SnapshotFreshness.samePlace(it.boundsNorm, asked.boundsNorm)))
        } || hands.textBeforeCursor(w.words.length + EXTRA_LETTERS)?.let { TypedWords.hold(w.words, it) } == true
    }

    /** Other words stand in the field and nobody types any more: the server decides what they mean. */
    private fun typedSomethingElse(w: Wait, now: SnapshotView): Boolean {
        val fields = now.elements.filter { it.isEditable && it.visible }.map { it.label }
        val first = w.fieldsAtFirst ?: fields.also { w.fieldsAtFirst = it }
        w.restingLooks = if (fields == w.fieldsLast) w.restingLooks + 1 else 0
        w.fieldsLast = fields
        return fields.any { it.isNotEmpty() && it !in first } && fields.size == first.size &&
            w.restingLooks >= TYPING_RESTS && !fieldHolds(w, now)
    }

    companion object {
        const val USER_TAPPED_OTHER = "user_tapped_other"
        const val CANNOT_SCROLL = "cannot_scroll"
        const val TYPED_OTHER = "typed_other"
        const val USER_STUCK = "user_stuck"
        const val HINT_MS = 20_000L

        /** After this many hints another way is offered. */
        const val STUCK_AFTER = 2

        /** Looks (of [LOOK_MS]) without a new letter. Slow typists pause for some seconds. */
        private const val TYPING_RESTS = 10
        const val LOOK_MS = 1_000L
        private const val STEADY_LOOKS = 2
        private val NOT_SELECTED = Regex("""\b(?:not |un)selected\b""", RegexOption.IGNORE_CASE)

        /** Smaller moves can be the phone's own: adaptive brightness drifts by itself. */
        private const val SLID = 0.04f
        private const val MOSTLY_NEW = 0.3f
        private const val HALF = 0.5f
        private const val SLACK = 0.02f
        private const val MOVED = 0.3f
        private const val PLACES = 100

        /** A space the keyboard adds after a word. */
        private const val EXTRA_LETTERS = 4
    }
}
