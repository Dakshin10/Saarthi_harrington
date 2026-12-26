package ai.saarthi.action

import ai.saarthi.overlay.GlassSurfaces
import ai.saarthi.overlay.SaarthiFonts
import ai.saarthi.overlay.SaarthiTokens
import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.drawable.Drawable
import android.graphics.drawable.RippleDrawable
import android.view.View
import android.view.animation.LinearInterpolator
import android.widget.Button
import android.widget.TextView

/** Text and buttons of the Action Mode windows, in Saarthi's colours and fonts. */
internal class OverlayKit(val context: Context) {
    val palette = SaarthiTokens.LIGHT
    val density = context.resources.displayMetrics.density

    /** Large text: buttons go below each other instead of side by side. */
    val bigText = context.resources.configuration.fontScale > 1.3f

    fun dp(v: Int): Int = (v * density).toInt()

    fun label(value: String, sp: Float, bold: Boolean = false, color: Int = palette.ink) = TextView(context).apply {
        text = value
        textSize = sp
        setTextColor(color)
        SaarthiFonts.apply(this, bold)
    }

    fun primaryButton(label: String, onClick: () -> Unit): Button =
        button(label, palette.onPrimary, GlassSurfaces.button(density, BUTTON_RADIUS_DP), onClick)

    fun plainButton(label: String, onClick: () -> Unit): Button =
        button(label, palette.ink, GlassSurfaces.plainButton(density, BUTTON_RADIUS_DP), onClick)

    private fun button(label: String, color: Int, face: Drawable, onClick: () -> Unit) = Button(context).apply {
        text = label
        isAllCaps = false
        textSize = 20f
        setTextColor(color)
        SaarthiFonts.apply(this, bold = true)
        minHeight = dp(BUTTON_HEIGHT_DP)
        setPadding(dp(12), dp(8), dp(12), dp(8))
        stateListAnimator = null
        background = RippleDrawable(ColorStateList.valueOf(0x33F2A356), face, null)
        setOnClickListener { onClick() }
    }

    companion object {
        const val BUTTON_RADIUS_DP = 32f
        const val BUTTON_HEIGHT_DP = 64
    }
}

/** The round Stop button: a red square in a red ring, with a moving arc while Saarthi works. */
@SuppressLint("ViewConstructor")
internal class StopButtonView(context: Context, stopColor: Int) : View(context) {
    private val density = resources.displayMetrics.density
    private val disc = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        setShadowLayer(INSET_DP * 0.8f * density, 0f, density, 0x55B4664A)
    }
    private val track = stroke(0x2EA82A17)
    private val arc = stroke(stopColor)
    private val square = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = stopColor }
    private var angle = 0f
    private var spin: ValueAnimator? = null

    private fun stroke(c: Int) = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 3.5f * density
        strokeCap = Paint.Cap.ROUND
        color = c
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (!ValueAnimator.areAnimatorsEnabled()) return
        spin = ValueAnimator.ofFloat(0f, 360f).apply {
            duration = SPIN_MS
            interpolator = LinearInterpolator()
            repeatCount = ValueAnimator.INFINITE
            addUpdateListener {
                angle = it.animatedValue as Float
                invalidate()
            }
            start()
        }
    }

    override fun onDetachedFromWindow() {
        spin?.cancel()
        spin = null
        super.onDetachedFromWindow()
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val size = (SIZE_DP * density).toInt()
        setMeasuredDimension(size, size)
    }

    override fun onDraw(canvas: Canvas) {
        val c = width / 2f
        val r = c - INSET_DP * density
        canvas.drawCircle(c, c, r, disc)
        val ring = r - 5 * density
        canvas.drawCircle(c, c, ring, track)
        canvas.drawArc(c - ring, c - ring, c + ring, c + ring, angle - 90, ARC_DEGREES, false, arc)
        val s = r * 0.3f
        canvas.drawRoundRect(c - s, c - s, c + s, c + s, s * 0.35f, s * 0.35f, square)
    }

    companion object {
        /** Drawn size 64 dp, with room around it for the shadow. */
        const val SIZE_DP = 76
        const val INSET_DP = 6
        private const val ARC_DEGREES = 110f
        private const val SPIN_MS = 1_400L
    }
}
