package ai.saarthi.action.exec

import ai.saarthi.accessibility.AndroidSnapshotSource
import ai.saarthi.action.core.ActionCommandMapper
import ai.saarthi.action.core.ActionExecutor
import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.LocalActionSafety
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.Pane
import ai.saarthi.action.core.ScrollRoom
import ai.saarthi.action.core.ViewElement
import ai.saarthi.action.core.WindowCover
import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.app.KeyguardManager
import android.graphics.Path
import android.graphics.Rect
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.accessibility.AccessibilityWindowInfo

/**
 * Default executor: the accessibility service's own gesture API (no root, no Shizuku).
 *
 * - Every input belongs to a turn. [releaseAll] (Stop) starts a new turn, so a gesture that
 *   completes after Stop reports REFUSED and the run ignores it.
 * - Each gesture is one complete stroke (never `willContinue`), so the finger always lifts.
 * - Swipes are clamped clear of the status bar, the navigation bar and the side back-gesture zones.
 * - Typing goes through [ActionTypist] (IME connection, ACTION_SET_TEXT fallback). It refuses
 *   password fields.
 * - [canControl] is false on a locked phone and on denied apps (Saarthi itself, payments,
 *   permission prompts, installers).
 */
class AccessibilityActionExecutor(
    private val service: AccessibilityService,
    private val typist: ActionTypist,
    private val sliders: SliderMover = SliderMover(service),
) : ActionExecutor {
    private val handler = Handler(Looper.getMainLooper())

    @Volatile
    private var turn = 0

    override var reason: String? = null
        private set

    // The whole screen, as the page is measured. displayMetrics may leave out the system bars: on a
    // Redmi it is 2254 of 2400, and every place counted with it was off by up to a row.
    override val screenWidth: Int get() = AndroidSnapshotSource.readPhysicalScreenSize(service).first
    override val screenHeight: Int get() = AndroidSnapshotSource.readPhysicalScreenSize(service).second

    override fun canControl(): Boolean {
        if (isLocked()) return false
        val pkg = frontPackage() ?: return false
        return !LocalActionSafety.isDeniedPackage(pkg)
    }

    override fun userMustAnswer(): Boolean = !isLocked() && frontPackage() in LocalActionSafety.SYSTEM_PROMPT_PACKAGES

    override fun userIsInSaarthi(): Boolean = !isLocked() && frontPackage() == service.packageName

    override fun coveredAt(x: Float, y: Float): Boolean {
        val w = screenWidth.toFloat()
        val h = screenHeight.toFloat()
        val panes = runCatching { service.windows }.getOrNull().orEmpty().mapNotNull { window ->
            val system = when (window.type) {
                AccessibilityWindowInfo.TYPE_SYSTEM -> true
                AccessibilityWindowInfo.TYPE_APPLICATION -> false
                else -> return@mapNotNull null // the keyboard, and Saarthi's own windows
            }
            val at = Rect().also(window::getBoundsInScreen)
            Pane(window.layer, system, at.left / w, at.top / h, at.right / w, at.bottom / h)
        }
        return WindowCover.covers(panes, x / w, y / h)
    }

    private fun isLocked(): Boolean = service.getSystemService(KeyguardManager::class.java)?.isKeyguardLocked == true

    private fun frontPackage(): String? = runCatching { service.rootInActiveWindow?.packageName?.toString() }.getOrNull()

    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) =
        stroke(point(x, y), TAP_MS, done)

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) = stroke(point(x, y), LONG_PRESS_MS, done)

    override fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, done: (Outcome) -> Unit) {
        val w = screenWidth.toFloat()
        val h = screenHeight.toFloat()
        val path = Path().apply {
            moveTo(clampX(x1, w), clampY(y1, h))
            lineTo(clampX(x2, w), clampY(y2, h))
        }
        stroke(path, SWIPE_MS, done)
    }

    private fun rowOf(slider: ViewElement) = Rect(
        (slider.boundsNorm[0] * screenWidth).toInt(), (slider.boundsNorm[1] * screenHeight).toInt(),
        (slider.boundsNorm[2] * screenWidth).toInt(), (slider.boundsNorm[3] * screenHeight).toInt(),
    )

    override fun sliderValue(slider: ViewElement): Float? = sliders.value(rowOf(slider))

    override fun textBeforeCursor(length: Int): String? = typist.beforeCursor(length)

    override fun canScroll(down: Boolean): Boolean {
        val root = runCatching { service.rootInActiveWindow }.getOrNull() ?: return true
        return ScrollRoom.has(ScrollReader.read(root), down)
    }

    override fun hasMoreBelow(): Boolean {
        val root = runCatching { service.rootInActiveWindow }.getOrNull() ?: return false
        return ScrollRoom.known(ScrollReader.read(root), down = true)
    }

    override fun slide(slider: ViewElement, up: Boolean, done: (Outcome) -> Unit) {
        reason = null
        val myTurn = turn
        val problem = sliders.move(rowOf(slider), up, isBrightness = slider.label.contains("brightness", ignoreCase = true))
        if (problem != null) {
            reason = problem
            post(done, Outcome.REFUSED)
            return
        }
        val handle = sliders.handle()
        if (handle == null) {
            reason = "slider_lost"
            post(done, Outcome.REFUSED)
            return
        }
        tap(handle.x, handle.y) { pressed ->
            if (pressed == Outcome.DONE) awaitMoved(myTurn, MOVED_TRIES, done) else done(pressed)
        }
    }

    private fun awaitMoved(myTurn: Int, triesLeft: Int, done: (Outcome) -> Unit) {
        handler.postDelayed({
            when {
                myTurn != turn -> done(Outcome.REFUSED)
                sliders.moved() -> done(Outcome.DONE)
                triesLeft == 0 -> {
                    reason = "slider_not_moved"
                    done(Outcome.REFUSED)
                }
                else -> awaitMoved(myTurn, triesLeft - 1, done)
            }
        }, FOCUS_POLL_MS)
    }

    override fun typeText(text: String, done: (Outcome) -> Unit) {
        reason = null
        typeWhenFocused(text, turn, FOCUS_TRIES, done)
    }

    /** The field was only just tapped: some apps (Chrome) swap in a new field first. */
    private fun typeWhenFocused(text: String, myTurn: Int, triesLeft: Int, done: (Outcome) -> Unit) {
        when {
            myTurn != turn -> post(done, Outcome.REFUSED)
            typist.hasField() || triesLeft == 0 ->
                typist.type(text) { outcome ->
                    reason = typist.refusal
                    post(done, if (myTurn == turn) outcome else Outcome.REFUSED)
                }
            else -> handler.postDelayed({ typeWhenFocused(text, myTurn, triesLeft - 1, done) }, FOCUS_POLL_MS)
        }
    }

    override fun key(key: ActionKey, done: (Outcome) -> Unit) {
        when (key) {
            ActionKey.BACK -> globalBack(done)
            ActionKey.HOME -> globalHome(done)
            ActionKey.ENTER -> typist.sendKey(KeyEvent.KEYCODE_ENTER) { post(done, it) }
            ActionKey.TAB -> typist.sendKey(KeyEvent.KEYCODE_TAB) { post(done, it) }
            ActionKey.DELETE -> typist.sendKey(KeyEvent.KEYCODE_DEL) { post(done, it) }
        }
    }

    override fun globalBack(done: (Outcome) -> Unit) = global(AccessibilityService.GLOBAL_ACTION_BACK, done)

    override fun globalHome(done: (Outcome) -> Unit) = global(AccessibilityService.GLOBAL_ACTION_HOME, done)

    override fun releaseAll() {
        // Late completions of the old turn are reported as REFUSED. Strokes are at most
        // LONG_PRESS_MS long and always lift, so nothing stays pressed.
        turn++
    }

    private fun global(action: Int, done: (Outcome) -> Unit) {
        val ok = runCatching { service.performGlobalAction(action) }.getOrDefault(false)
        post(done, if (ok) Outcome.DONE else Outcome.REFUSED)
    }

    private fun stroke(path: Path?, durationMs: Long, done: (Outcome) -> Unit) {
        reason = null
        if (path == null) {
            post(done, Outcome.INVALID)
            return
        }
        val myTurn = turn
        var answered = false
        val once: (Outcome) -> Unit = { o ->
            if (!answered) {
                answered = true
                done(o)
            }
        }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0L, durationMs))
            .build()
        val accepted = runCatching {
            service.dispatchGesture(
                gesture,
                object : AccessibilityService.GestureResultCallback() {
                    override fun onCompleted(gestureDescription: GestureDescription?) {
                        once(if (myTurn == turn) Outcome.DONE else Outcome.REFUSED)
                    }

                    override fun onCancelled(gestureDescription: GestureDescription?) {
                        reason = "gesture_cancelled"
                        once(Outcome.REFUSED)
                    }
                },
                handler,
            )
        }.getOrDefault(false)
        if (!accepted) {
            reason = "gesture_not_accepted"
            post(once, Outcome.REFUSED)
        }
    }

    private fun point(x: Float, y: Float): Path? {
        val w = screenWidth.toFloat()
        val h = screenHeight.toFloat()
        if (x.isNaN() || y.isNaN() || x < 0f || y < 0f || x >= w || y >= h) return null
        return Path().apply { moveTo(x, y) }
    }

    private fun clampX(x: Float, w: Float): Float =
        x.coerceIn(w * ActionCommandMapper.EDGE_SIDE * 2, w * (1f - ActionCommandMapper.EDGE_SIDE * 2))

    private fun clampY(y: Float, h: Float): Float =
        y.coerceIn(h * ActionCommandMapper.EDGE_TOP * 2, h * (1f - ActionCommandMapper.EDGE_BOTTOM * 2))

    private fun post(done: (Outcome) -> Unit, outcome: Outcome) {
        handler.post { done(outcome) }
    }

    private companion object {
        const val TAP_MS = 60L
        const val LONG_PRESS_MS = 650L
        const val SWIPE_MS = 320L
        const val FOCUS_TRIES = 8
        const val FOCUS_POLL_MS = 150L
        const val MOVED_TRIES = 8
    }
}
