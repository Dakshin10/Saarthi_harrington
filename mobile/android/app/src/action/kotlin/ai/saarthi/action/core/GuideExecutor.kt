package ai.saarthi.action.core

import ai.saarthi.mode.UserEvent
import ai.saarthi.resolve.ClickAttributor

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
 * the server plans again on the new screen). There is no time limit; the instruction is repeated
 * every [HINT_MS].
 */
class GuideExecutor(
    private val hands: ActionExecutor,
    private val screen: ScreenSource,
    private val pointer: GuidePointer,
    private val scheduler: Scheduler,
) : ActionExecutor {
    private enum class Kind { TAP, TYPE, SCROLL, LEAVE }

    private class Wait(val kind: Kind, var aim: Aim, val words: String, val done: (Outcome) -> Unit) {
        var scrolled = false
        var changedLooks = 0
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

    override fun aim(aim: Aim) {
        this.aim = aim
    }

    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) {
        // Before typing the core taps the field; the user is asked for both at once in typeText.
        if (aim?.action == StepAction.TYPE_TEXT) done(Outcome.DONE) else ask(Kind.TAP, done)
    }

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) = ask(Kind.TAP, done)

    override fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, done: (Outcome) -> Unit) = ask(Kind.SCROLL, done)

    override fun typeText(text: String, done: (Outcome) -> Unit) = ask(Kind.TYPE, done, text)

    override fun globalBack(done: (Outcome) -> Unit) = ask(Kind.LEAVE, done)

    override fun globalHome(done: (Outcome) -> Unit) = ask(Kind.LEAVE, done)

    override fun key(key: ActionKey, done: (Outcome) -> Unit) = done(Outcome.REFUSED)

    override fun releaseAll() {
        wait?.timers?.values?.forEach { it() }
        wait = null
        aim = null
        pointer.clear()
    }

    private fun ask(kind: Kind, done: (Outcome) -> Unit, words: String = "") {
        val target = aim
        reason = null
        if (target == null) {
            done(Outcome.INVALID)
            return
        }
        val w = Wait(kind, target, plain(words), done)
        wait = w
        if (target.element != null) pointer.ring(target)
        // Not over the lock screen or Saarthi itself: the user is not at the step then.
        repeat(w, "hint", HINT_MS) { if (canControl()) pointer.hint() }
        repeat(w, "look", LOOK_MS) { look(w) }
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
        pointer.clear()
        w.done(outcome)
    }

    // --- what the user does ---------------------------------------------------------------

    fun onUserEvent(event: UserEvent) {
        val w = wait ?: return
        when (event) {
            is UserEvent.Clicked -> onClick(w, event.source)
            is UserEvent.Typed -> if (w.kind == Kind.TYPE && holds(w, event.text)) end(w, Outcome.DONE)
            UserEvent.Scrolled -> w.scrolled = true
        }
    }

    private fun onClick(w: Wait, source: ClickAttributor.ClickSource) {
        // While typing, clicks are on the field or a suggestion; going back is often a click itself.
        if (w.kind == Kind.TYPE || w.kind == Kind.LEAVE) return
        val el = w.aim.element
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
        if (!canControl()) return
        val now = screen.capture() ?: return
        val changed = when (w.kind) {
            Kind.TAP -> targetReacted(w.aim, now)
            Kind.TYPE -> now.elements.none { it.isEditable } && kept(w.aim.view, now) < MOSTLY_NEW
            Kind.SCROLL -> moved(w.aim.view, now) > (if (w.scrolled) 0f else MOVED)
            Kind.LEAVE -> now.packageName != w.aim.view.packageName || kept(w.aim.view, now) < HALF
        }
        if ((w.kind == Kind.TYPE && fieldHolds(w, now)) || (w.kind == Kind.TAP && switched(w.aim, now))) {
            end(w, Outcome.DONE)
            return
        }
        if (w.kind == Kind.TAP && !changed) follow(w, now)
        // Twice in a row: a page that is still being drawn is not an answer yet.
        w.changedLooks = if (changed) w.changedLooks + 1 else 0
        if (w.changedLooks < STEADY_LOOKS) return
        // Another app in front without a click may be a phone call: nobody saw the control pressed.
        val otherApp = now.packageName != w.aim.view.packageName
        val elsewhere = when (w.kind) {
            Kind.TAP -> otherApp || w.scrolled
            Kind.TYPE -> true
            Kind.SCROLL -> otherApp
            Kind.LEAVE -> false
        }
        if (elsewhere) end(w, Outcome.INVALID, USER_TAPPED_OTHER) else end(w, Outcome.DONE)
    }

    /** The page moved a little under the ring: keep it on its control. */
    private fun follow(w: Wait, now: SnapshotView) {
        val el = w.aim.element ?: return
        val same = SnapshotFreshness.reidentify(el, now) ?: return
        w.scrolled = false // it is still there: a change from now on is not the scroll's
        if (same.boundsNorm == el.boundsNorm) return
        w.aim = w.aim.copy(element = el.copy(boundsNorm = same.boundsNorm))
        pointer.ring(w.aim)
    }

    /** The control itself changed its state: only a press on it does that, however the page moved. */
    private fun switched(aim: Aim, now: SnapshotView): Boolean {
        val el = aim.element ?: return false
        if (el.checked == null || now.packageName != aim.view.packageName) return false
        val same = SnapshotFreshness.reidentify(el, now) ?: return false
        return same.checked != null && same.checked != el.checked
    }

    /** The control is gone, was switched, or another page is showing. */
    private fun targetReacted(aim: Aim, now: SnapshotView): Boolean {
        val el = aim.element ?: return false
        if (now.packageName != aim.view.packageName) return true
        val same = SnapshotFreshness.reidentify(el, now)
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

    private fun holds(w: Wait, text: String) = w.words.isNotEmpty() && w.words in plain(text)

    private fun fieldHolds(w: Wait, now: SnapshotView) = now.elements.any { it.isEditable && holds(w, it.label) }

    companion object {
        const val USER_TAPPED_OTHER = "user_tapped_other"
        const val HINT_MS = 20_000L
        const val LOOK_MS = 1_000L
        private const val STEADY_LOOKS = 2
        private const val MOSTLY_NEW = 0.3f
        private const val HALF = 0.5f
        private const val SLACK = 0.02f
        private const val MOVED = 0.3f
        private const val PLACES = 100
    }
}
