package ai.saarthi.action

import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.ConfirmPrompt
import ai.saarthi.action.core.ConfirmPrompter
import ai.saarthi.action.core.OverlayText
import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/**
 * What the user sees during a run, drawn as accessibility overlays (no extra permission):
 * - a banner at the top ("Saarthi is doing this for you") with the current step's caption;
 * - a large Stop button that stays on top for the whole run;
 * - a short ripple where Saarthi taps;
 * - the confirm card (Yes / No). Dismissing it or failing to show it counts as "No".
 *
 * Text is in the user's app language, not the phone's system language.
 */
class ActionOverlay(
    private val service: AccessibilityService,
    private val language: String,
    private val onStop: () -> Unit,
) : ConfirmPrompter {
    private val wm = service.getSystemService(WindowManager::class.java)
    private val ctx: Context = service

    private fun text(key: OverlayText.Key) = OverlayText.get(key, language)
    private val density = service.resources.displayMetrics.density
    private var banner: TextView? = null
    private var stop: Button? = null
    private var card: View? = null

    fun showRun(caption: String) {
        if (stop == null) {
            stop = Button(ctx).apply {
                text = text(OverlayText.Key.STOP)
                isAllCaps = false
                textSize = 22f
                setTextColor(Color.WHITE)
                minHeight = dp(72)
                minWidth = dp(140)
                background = rounded(Color.rgb(0xC6, 0x28, 0x28))
                contentDescription = text(OverlayText.Key.STOP)
                setOnClickListener { onStop() }
            }
            // Left edge, middle: clear of most send/next buttons (bottom right) and back arrows (top left).
            add(stop!!, Gravity.START or Gravity.CENTER_VERTICAL, touchable = true, x = dp(8), y = 0)
        }
        if (banner == null) {
            banner = TextView(ctx).apply {
                textSize = 18f
                setTextColor(Color.WHITE)
                setPadding(dp(16), dp(10), dp(16), dp(10))
                background = rounded(Color.argb(0xE6, 0x1A, 0x23, 0x7E))
            }
            add(banner!!, Gravity.TOP or Gravity.CENTER_HORIZONTAL, touchable = false, x = 0, y = dp(32))
        }
        banner?.text = caption.ifBlank { text(OverlayText.Key.BANNER) }
    }

    /** True when (x, y) would land on the Stop button. */
    fun stopCovers(x: Float, y: Float): Boolean {
        val v = stop ?: return false
        if (!v.isAttachedToWindow) return false
        val loc = IntArray(2)
        v.getLocationOnScreen(loc)
        val pad = dp(12)
        return x >= loc[0] - pad && x <= loc[0] + v.width + pad && y >= loc[1] - pad && y <= loc[1] + v.height + pad
    }

    /** Moves Stop to the other side of the screen (before a tap that would land on it). */
    fun moveStopAside() {
        val v = stop ?: return
        val lp = v.layoutParams as? WindowManager.LayoutParams ?: return
        val left = (lp.gravity and Gravity.RELATIVE_HORIZONTAL_GRAVITY_MASK) == Gravity.START
        lp.gravity = (if (left) Gravity.END else Gravity.START) or Gravity.CENTER_VERTICAL
        runCatching { wm.updateViewLayout(v, lp) }
    }

    fun ripple(x: Float, y: Float) {
        val size = dp(48)
        val dot = View(ctx).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(Color.argb(0x88, 0xFF, 0xC1, 0x07))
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
        dot.animate().scaleX(1.8f).scaleY(1.8f).alpha(0f).setDuration(450)
            .withEndAction { runCatching { wm.removeView(dot) } }.start()
    }

    override fun ask(prompt: ConfirmPrompt, answer: (ConfirmAnswer) -> Unit) {
        dismiss()
        val box = cardBox()
        box.addView(question(prompt.speech.ifBlank { text(OverlayText.Key.CONFIRM_TITLE) + " " + prompt.label }))
        val row = LinearLayout(ctx).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(bigButton(text(OverlayText.Key.NO), Color.rgb(0x61, 0x61, 0x61)) { answer(ConfirmAnswer.DENIED) })
        row.addView(bigButton(text(OverlayText.Key.YES), Color.rgb(0x2E, 0x7D, 0x32)) { answer(ConfirmAnswer.APPROVED) })
        box.addView(row)
        // Throws if the card cannot be shown: the run treats that as "No".
        showCard(box)
    }

    /**
     * A question or an offer after the run ("Want me to show you how I did that?"). One large
     * button per option; [onPick] is called at most once, and never after the card is dismissed.
     */
    fun offer(text: String, options: List<String>, onPick: (Int) -> Unit) {
        dismiss()
        val box = cardBox()
        box.addView(question(text))
        options.forEachIndexed { i, option ->
            box.addView(
                bigButton(option, Color.rgb(0x1A, 0x23, 0x7E)) {
                    dismiss()
                    onPick(i)
                }.apply {
                    layoutParams = LinearLayout.LayoutParams(
                        LinearLayout.LayoutParams.MATCH_PARENT,
                        LinearLayout.LayoutParams.WRAP_CONTENT,
                    ).apply { setMargins(0, dp(6), 0, dp(6)) }
                },
            )
        }
        runCatching { showCard(box) }
    }

    private fun cardBox() = LinearLayout(ctx).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(20), dp(20), dp(20), dp(20))
        background = rounded(Color.WHITE)
    }

    private fun question(value: String) = TextView(ctx).apply {
        text = value
        textSize = 24f
        setTextColor(Color.BLACK)
        setPadding(dp(4), 0, dp(4), dp(16))
    }

    /** Below the banner, across the screen. Stop moves under the card so both can be pressed. */
    private fun showCard(box: View) {
        val lp = params(touchable = true).apply {
            gravity = Gravity.TOP or Gravity.CENTER_HORIZONTAL
            width = service.resources.displayMetrics.widthPixels - dp(32)
            y = dp(CARD_TOP_DP)
        }
        wm.addView(box, lp)
        card = box
        box.post { keepStopClearOf(box) }
    }

    private fun keepStopClearOf(box: View) {
        val v = stop ?: return
        if (!v.isAttachedToWindow || !box.isAttachedToWindow) return
        val stopAt = IntArray(2).also(v::getLocationOnScreen)
        val boxAt = IntArray(2).also(box::getLocationOnScreen)
        val overlap = boxAt[1] + box.height + dp(8) - stopAt[1]
        if (overlap <= 0) return
        val lp = v.layoutParams as? WindowManager.LayoutParams ?: return
        lp.y += overlap
        runCatching { wm.updateViewLayout(v, lp) }
    }

    override fun dismiss() {
        card?.let { runCatching { wm.removeView(it) } }
        card = null
        val v = stop ?: return
        val lp = v.layoutParams as? WindowManager.LayoutParams ?: return
        if (lp.y == 0) return
        lp.y = 0
        runCatching { wm.updateViewLayout(v, lp) }
    }

    fun hideAll() {
        dismiss()
        banner?.let { runCatching { wm.removeView(it) } }
        stop?.let { runCatching { wm.removeView(it) } }
        banner = null
        stop = null
    }

    private fun bigButton(label: String, color: Int, onClick: () -> Unit) = Button(ctx).apply {
        text = label
        isAllCaps = false
        textSize = 20f
        setTextColor(Color.WHITE)
        minHeight = dp(64)
        background = rounded(color)
        setOnClickListener { onClick() }
        layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
            setMargins(dp(6), 0, dp(6), 0)
        }
    }

    private fun add(view: View, gravity: Int, touchable: Boolean, x: Int, y: Int) {
        val lp = params(touchable).apply {
            this.gravity = gravity
            this.x = x
            this.y = y
        }
        runCatching { wm.addView(view, lp) }
    }

    private fun params(touchable: Boolean) = WindowManager.LayoutParams(
        WindowManager.LayoutParams.WRAP_CONTENT,
        WindowManager.LayoutParams.WRAP_CONTENT,
        WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
            (if (touchable) 0 else WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE),
        PixelFormat.TRANSLUCENT,
    )

    private fun rounded(color: Int) = GradientDrawable().apply {
        cornerRadius = dp(16).toFloat()
        setColor(color)
    }

    private fun dp(v: Int): Int = (v * density).toInt()

    private companion object {
        /** Clear of the banner and of most app bars. */
        const val CARD_TOP_DP = 112
    }
}
