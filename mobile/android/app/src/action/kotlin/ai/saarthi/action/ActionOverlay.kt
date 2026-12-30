package ai.saarthi.action

import ai.saarthi.accessibility.AndroidSnapshotSource
import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.ConfirmPrompt
import ai.saarthi.action.core.ConfirmPrompter
import ai.saarthi.action.core.OverlayText
import ai.saarthi.action.core.RunSteps
import ai.saarthi.action.core.SwipeWay
import ai.saarthi.overlay.FlowerArt
import android.accessibilityservice.AccessibilityService
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.view.inputmethod.InputMethodManager
import android.widget.TextView

/** Lets the user change the message on the confirm card. */
interface MessageEditing {
    /** Whether [message] can be changed in the request that is running. */
    fun possible(message: String): Boolean

    /** The user is changing the message: the run ends now, with nothing sent. */
    fun begin()

    fun done(message: String, edited: String)

    fun cancelled()
}

/**
 * What the user sees during a run, drawn as accessibility overlays (no extra permission):
 * - the dock at the bottom: a small bar with the current step. Touches go through it; it moves to
 *   the top before a step near the bottom;
 * - the round Stop button, in a window of its own, there for the whole run;
 * - a short ripple where Saarthi taps, and a light veil behind a question;
 * - the confirm card (No / Yes). Dismissing it or failing to show it counts as "No".
 *
 * Text is in the user's app language, not the phone's system language.
 */
class ActionOverlay(
    private val service: AccessibilityService,
    private val language: String,
    private val editing: MessageEditing,
    /** Guide mode: the user works in the other app, so it is never veiled. */
    private val guided: Boolean = false,
    private val onStop: () -> Unit,
) : ConfirmPrompter, MovableOverlay {
    private val wm = service.getSystemService(WindowManager::class.java)
    private val kit = OverlayKit(service)
    private val cards = ActionCards(kit, language)
    private val screen = ScreenEdges.of(service)
    private val screenHeight get() = AndroidSnapshotSource.readPhysicalScreenSize(service).second
    private var steps = RunSteps()
    private var veil: View? = null
    private var dock: RunDockView? = null
    private var dockOnTop = false
    private var aside = false
    private var stop: StopButtonView? = null
    private var card: FlowerCardView? = null
    private var ring: GuideRingView? = null
    private var arrow: SwipeArrowView? = null
    private var help: GuideHelpBar? = null
    private var hearing: TextView? = null

    private fun text(key: OverlayText.Key) = OverlayText.get(key, language)

    private fun dp(v: Int) = kit.dp(v)

    // --- while Saarthi works --------------------------------------------------------------

    /** Shows the run with [caption] as its current step; a blank caption keeps the last one. */
    fun showRun(caption: String) {
        // Guide mode shows the one step to do now: a list would cover the page the user must tap on.
        steps = (if (guided && caption.isNotBlank()) RunSteps() else steps).plus(caption)
        render(null)
    }

    /** Shows [line] for a moment without adding a step ("One moment."). */
    fun showWaiting(line: String) = render(line)

    private fun render(line: String?) {
        // Windows lie in the order they are added: the ring first, below everything else.
        if (guided) addRing()
        val view = dock ?: RunDockView(kit, language).also(::addDock)
        if (stop == null) addStop()
        view.showRun(steps, line)
    }

    private fun addDock(view: RunDockView) {
        dock = view
        dockOnTop = false
        val lp = params(touchable = false).apply {
            width = LayoutParams.MATCH_PARENT
            gravity = Gravity.BOTTOM
            y = screen.bottom
        }
        runCatching { wm.addView(view, lp) }
        // The bar grows with a long line: while it hangs from the top, Stop follows its lower end.
        view.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
            view.post {
                if (dockOnTop) placeStop()
                placeHelp()
            }
        }
    }

    private fun addStop() {
        val view = StopButtonView(service, kit.palette.danger).apply {
            contentDescription = text(OverlayText.Key.STOP)
            isFocusable = true
            setOnClickListener { onStop() }
        }
        stop = view
        runCatching { wm.addView(view, stopParams()) }
    }

    /** At the right end of the dock; centred below the card while a question is open. */
    private fun stopParams() = params(touchable = true).apply {
        val edge = dp(RunDockView.STOP_EDGE_DP)
        when {
            card != null -> {
                gravity = Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
                y = screen.bottom
            }
            dockOnTop -> {
                gravity = Gravity.TOP or Gravity.END
                x = edge
                y = screen.top + (dock?.height ?: 0) - edge - dp(StopButtonView.SIZE_DP)
            }
            else -> {
                gravity = Gravity.BOTTOM or Gravity.END
                x = edge
                y = screen.bottom + edge
            }
        }
    }

    private fun placeStop() {
        val view = stop ?: return
        runCatching { wm.updateViewLayout(view, stopParams()) }
    }

    /** True when (x, y) would land under the dock or on the Stop button, or near the bottom beside them. */
    override fun covers(x: Float, y: Float): Boolean =
        (dock != null && !dockOnTop && y > screenHeight * LOW_SHARE) || under(dock, x, y) || under(stop, x, y) || under(help, x, y)

    private fun under(view: View?, x: Float, y: Float): Boolean {
        if (view == null || !view.isAttachedToWindow || view.visibility != View.VISIBLE) return false
        val at = IntArray(2).also(view::getLocationOnScreen)
        val pad = dp(12)
        return x >= at[0] - pad && x <= at[0] + view.width + pad && y >= at[1] - pad && y <= at[1] + view.height + pad
    }

    /** Moves the dock and Stop to the other end of the screen, so the user can see what is tapped. */
    override fun moveAside() {
        placeDock(onTop = !dockOnTop)
    }

    private fun placeDock(onTop: Boolean) {
        val view = dock ?: return
        val lp = view.layoutParams as? LayoutParams ?: return
        dockOnTop = onTop
        lp.gravity = if (dockOnTop) Gravity.TOP else Gravity.BOTTOM
        lp.y = if (dockOnTop) screen.top else screen.bottom
        runCatching { wm.updateViewLayout(view, lp) }
        placeStop()
        placeHelp()
    }

    // --- while the user looks for an app ----------------------------------------------------

    /** The ring, with Saarthi's own windows at the other end of the screen. */
    fun showGuideRing(boundsNorm: List<Float>) {
        placeDock(onTop = (boundsNorm[1] + boundsNorm[3]) / 2 > 0.5f)
        showRing(boundsNorm, warning = false)
    }

    /** At the top, where neither the swipe from below nor the app list's search bar is. */
    fun showHelp(label: String, talk: String, onHelp: () -> Unit, onTalk: () -> Unit) {
        if (help != null) return
        val view = GuideHelpBar(kit, label, talk, onHelp, onTalk)
        if (ring?.marking != true) placeDock(onTop = true)
        if (runCatching { wm.addView(view, helpParams()) }.isFailure) return
        help = view
    }

    fun hideHelp() {
        val view = help ?: return
        help = null
        remove(view)
        placeDock(onTop = false)
    }

    /** Next to the dock, on the side of the page. */
    private fun helpParams() = params(touchable = true).apply {
        width = LayoutParams.MATCH_PARENT
        gravity = if (dockOnTop) Gravity.TOP else Gravity.BOTTOM
        y = (if (dockOnTop) screen.top else screen.bottom) + (dock?.height?.takeIf { it > 0 } ?: dp(HELP_GAP_DP))
    }

    private fun placeHelp() {
        val view = help ?: return
        val lp = helpParams()
        val old = view.layoutParams as? LayoutParams
        if (old?.y == lp.y && old.gravity == lp.gravity) return
        runCatching { wm.updateViewLayout(view, lp) }
    }

    fun showArrow(way: SwipeWay) {
        hideArrow()
        placeDock(onTop = true)
        val view = SwipeArrowView(service, way, kit.palette.accent)
        val lp = params(touchable = false).apply {
            gravity = Gravity.CENTER
            y = dp(ARROW_DOWN_DP)
        }
        if (runCatching { wm.addView(view, lp) }.isSuccess) arrow = view
    }

    fun hideArrow() {
        arrow?.let(::remove)
        arrow = null
    }

    /** A question in the middle of a run: Stop stays, and the page behind it stays clear. */
    fun askDuringRun(question: String, options: List<String>, onPick: (Int) -> Unit) {
        hideRing()
        hideArrow()
        val view = cards.offer(question, options, celebrate = false) { i -> if (card != null) onPick(i) }
        val line = kit.label(" ", 17f, color = kit.palette.inkMuted).apply { gravity = Gravity.CENTER }
        view.add(line, 12)
        help?.visibility = View.GONE
        if (runCatching { showCard(view) }.isFailure) {
            help?.visibility = View.VISIBLE
            return
        }
        hearing = line
    }

    fun closeQuestion() {
        hearing = null
        help?.visibility = View.VISIBLE
        dismiss()
    }

    /** Shows that the microphone is open. */
    fun showListening(on: Boolean, line: String) {
        help?.setListening(on)
        hearing?.text = if (on) line else " "
    }

    fun ripple(x: Float, y: Float) {
        val size = dp(48)
        val dot = View(service).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(FlowerArt.withAlpha(kit.palette.accent, 0.55f))
                setStroke(dp(2), FlowerArt.withAlpha(kit.palette.primary, 0.8f))
            }
        }
        val lp = params(touchable = false).apply {
            gravity = Gravity.TOP or Gravity.START
            width = size
            height = size
            this.x = (x - size / 2).toInt()
            this.y = (y - size / 2).toInt()
        }
        if (runCatching { wm.addView(dot, lp) }.isFailure) return
        dot.animate().scaleX(1.8f).scaleY(1.8f).alpha(0f).setDuration(RIPPLE_MS).withEndAction { remove(dot) }.start()
    }

    /** Marks the control the user should tap; [boundsNorm] is left, top, right, bottom from 0 to 1. */
    fun showRing(boundsNorm: List<Float>, warning: Boolean, dim: Boolean = true) {
        addRing()?.mark(boundsNorm, if (warning) kit.palette.danger else kit.palette.accent, dim)
    }

    /** Added below Saarthi's own windows, and unseen until it marks something: it never dims them. */
    private fun addRing(): GuideRingView? {
        ring?.let { return it }
        val view = GuideRingView(service)
        if (runCatching { wm.addView(view, coverParams()) }.isFailure) return null
        ring = view
        return view
    }

    fun hideRing() {
        ring?.clear()
    }

    /** The last word of the run, as a pill that goes away by itself. */
    fun finish(line: String, success: Boolean) {
        hideAll()
        if (line.isBlank()) return
        val view = RunDockView(kit, language)
        addDock(view)
        view.showEnd(line, success)
        view.postDelayed({ if (dock === view) hideAll() }, END_MS)
    }

    // --- cards ----------------------------------------------------------------------------

    override fun ask(prompt: ConfirmPrompt, answer: (ConfirmAnswer) -> Unit) {
        val message = prompt.details?.body
        val onEdit = if (message != null && editing.possible(message)) ({ edit(message) }) else null
        val view = cards.confirm(
            question = prompt.speech.ifBlank { "${text(OverlayText.Key.CONFIRM_TITLE)} ${prompt.label}" },
            details = prompt.details,
            onEdit = onEdit,
            onNo = { answer(ConfirmAnswer.DENIED) },
            onYes = { answer(ConfirmAnswer.APPROVED) },
        )
        // Throws if the card cannot be shown: the run treats that as "No".
        showCard(view)
    }

    /**
     * A question or an offer after the run ("Want me to show you how I did that?"). [onPick] is
     * called at most once, and never after the card is dismissed.
     */
    fun offer(text: String, options: List<String>, celebrate: Boolean, onPick: (Int) -> Unit) {
        hideAll()
        val view = cards.offer(text, options, celebrate) { i ->
            if (card == null) return@offer
            hideAll()
            onPick(i)
        }
        if (runCatching { showCard(view) }.isFailure) hideAll()
    }

    /** In the lower part of the screen, above the Stop button when there is one. */
    private fun showCard(view: FlowerCardView) {
        dismiss()
        if (!guided || dock == null) showVeil(VEIL_ASK)
        val lp = params(touchable = true).apply {
            width = LayoutParams.MATCH_PARENT
            gravity = Gravity.BOTTOM
            y = screen.bottom + if (stop != null) dp(StopButtonView.SIZE_DP) else 0
        }
        wm.addView(view, lp)
        card = view
        dock?.visibility = View.GONE
        placeStop()
        view.slideIn()
    }

    /** The card becomes a text field. The run has ended: nothing is sent while the user types. */
    private fun edit(message: String) {
        editing.begin()
        hideAll()
        val (view, field) = cards.edit(
            message,
            onCancel = {
                hideAll()
                editing.cancelled()
            },
            onDone = { edited ->
                hideAll()
                editing.done(message, edited)
            },
        )
        // At the top: the keyboard needs the lower half, and these windows lie above it.
        val lp = params(touchable = true).apply {
            flags = LayoutParams.FLAG_LAYOUT_IN_SCREEN or LayoutParams.FLAG_NOT_TOUCH_MODAL or
                LayoutParams.FLAG_HARDWARE_ACCELERATED
            width = LayoutParams.MATCH_PARENT
            gravity = Gravity.TOP
            y = screen.top
            softInputMode = LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE or LayoutParams.SOFT_INPUT_ADJUST_NOTHING
        }
        showVeil(VEIL_ASK)
        if (runCatching { wm.addView(view, lp) }.isFailure) {
            hideAll()
            editing.cancelled()
            return
        }
        card = view
        field.requestFocus()
        field.post { service.getSystemService(InputMethodManager::class.java)?.showSoftInput(field, 0) }
    }

    override fun dismiss() {
        val view = card ?: return
        card = null
        remove(view)
        if (dock != null) {
            dock?.visibility = View.VISIBLE
            if (!guided) showVeil(0f)
        } else {
            hideAll()
        }
        placeStop()
    }

    /**
     * While the user is back in Saarthi, nothing of a guide may lie over Saarthi's own page: the
     * keyboard and the buttons for the next request are there. Asked again and again, as new windows
     * may have come meanwhile. Hidden windows take no touches.
     */
    fun stepAside(away: Boolean) {
        if (!away && !aside) return
        aside = away
        listOfNotNull(card, stop, veil, ring, arrow, help).forEach { it.visibility = if (away) View.INVISIBLE else View.VISIBLE }
        dock?.visibility = when {
            card != null -> View.GONE
            away -> View.INVISIBLE
            else -> View.VISIBLE
        }
    }

    fun hideAll() {
        aside = false
        listOfNotNull(card, stop, dock, veil, ring, arrow, help).forEach(::remove)
        ring = null
        arrow = null
        help = null
        hearing = null
        card = null
        stop = null
        dock = null
        veil = null
    }

    // --- windows --------------------------------------------------------------------------

    /** A light veil over the other app: it stays readable, and touches go through. */
    private fun showVeil(alpha: Float) {
        val view = veil ?: addVeil() ?: return
        view.animate().alpha(alpha).setDuration(VEIL_MS).start()
    }

    private fun addVeil(): View? {
        val view = View(service).apply {
            setBackgroundColor(VEIL_COLOR)
            alpha = 0f
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        if (runCatching { wm.addView(view, coverParams()) }.isFailure) return null
        veil = view
        return view
    }

    /** The whole screen, edges included; touches go through. */
    private fun coverParams() = params(touchable = false).apply {
        width = LayoutParams.MATCH_PARENT
        height = LayoutParams.MATCH_PARENT
        flags = flags or LayoutParams.FLAG_LAYOUT_NO_LIMITS
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            fitInsetsTypes = 0
            layoutInDisplayCutoutMode = LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
        }
    }

    private fun remove(view: View) {
        runCatching { wm.removeView(view) }
    }

    private fun params(touchable: Boolean) = LayoutParams(
        LayoutParams.WRAP_CONTENT,
        LayoutParams.WRAP_CONTENT,
        LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
        LayoutParams.FLAG_NOT_FOCUSABLE or LayoutParams.FLAG_LAYOUT_IN_SCREEN or LayoutParams.FLAG_HARDWARE_ACCELERATED or
            (if (touchable) 0 else LayoutParams.FLAG_NOT_TOUCHABLE),
        PixelFormat.TRANSLUCENT,
    )

    private companion object {
        const val RIPPLE_MS = 450L
        const val VEIL_MS = 260L

        /** Until the dock has been measured. */
        const val HELP_GAP_DP = 124
        const val ARROW_DOWN_DP = 120

        /** Long enough to read two short lines. */
        const val END_MS = 5_000L
        const val VEIL_COLOR = 0xFFEFE7E2.toInt()
        const val VEIL_ASK = 0.6f

        /** From here down a step counts as near the bottom. */
        const val LOW_SHARE = 0.72f
    }
}
