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
                textSize = 22f
                setTextColor(Color.WHITE)
                minHeight = dp(72)
                minWidth = dp(140)
                background = rounded(Color.rgb(0xC6, 0x28, 0x28))
                contentDescription = text(OverlayText.Key.STOP)
                setOnClickListener { onStop() }
            }
            // Left edge, middle: clear of most send/next buttons (bottom right) and back arrows (top left).
            add(stop!!, Gravity.START or Gravity.CENTER_VERTICAL, touchable = true, margin = dp(8))
        }
        if (banner == null) {
            banner = TextView(ctx).apply {
                textSize = 18f
                setTextColor(Color.WHITE)
                setPadding(dp(16), dp(10), dp(16), dp(10))
                background = rounded(Color.argb(0xE6, 0x1A, 0x23, 0x7E))
            }
            add(banner!!, Gravity.TOP or Gravity.CENTER_HORIZONTAL, touchable = false, margin = dp(32))
        }
        val head = text(OverlayText.Key.BANNER)
        banner?.text = if (caption.isBlank()) head else "$head\n$caption"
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
        val box = LinearLayout(ctx).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(20), dp(24), dp(20))
            background = rounded(Color.WHITE)
        }
        box.addView(TextView(ctx).apply {
            text = text(OverlayText.Key.CONFIRM_TITLE)
            textSize = 22f
            setTextColor(Color.BLACK)
        })
        val detail = prompt.speech.ifBlank { prompt.label }
        if (detail.isNotBlank()) {
            box.addView(TextView(ctx).apply {
                text = detail
                textSize = 20f
                setTextColor(Color.DKGRAY)
                setPadding(0, dp(8), 0, dp(16))
            })
        }
        val row = LinearLayout(ctx).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(bigButton(text(OverlayText.Key.NO), Color.rgb(0x61, 0x61, 0x61)) { answer(ConfirmAnswer.DENIED) })
        row.addView(bigButton(text(OverlayText.Key.YES), Color.rgb(0x2E, 0x7D, 0x32)) { answer(ConfirmAnswer.APPROVED) })
        box.addView(row)
        card = box
        // Throws if the card cannot be shown: the run treats that as "No".
        wm.addView(box, params(touchable = true).apply { gravity = Gravity.CENTER })
    }

    override fun dismiss() {
        card?.let { runCatching { wm.removeView(it) } }
        card = null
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
        textSize = 20f
        setTextColor(Color.WHITE)
        minHeight = dp(64)
        background = rounded(color)
        setOnClickListener { onClick() }
        layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
            setMargins(dp(6), 0, dp(6), 0)
        }
    }

    private fun add(view: View, gravity: Int, touchable: Boolean, margin: Int) {
        val lp = params(touchable).apply {
            this.gravity = gravity
            x = margin
            y = margin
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
}
