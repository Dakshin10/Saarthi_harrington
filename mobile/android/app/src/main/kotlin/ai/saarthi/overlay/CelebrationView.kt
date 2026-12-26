package ai.saarthi.overlay

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.animation.LinearInterpolator
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.random.Random

/**
 * Phase 1b B2: confetti for the celebration. Lives in a full-screen NOT_TOUCHABLE window, so the
 * app underneath keeps every touch. Particles fall once (no flashing); with reduced motion they
 * are drawn once, still.
 */
class ConfettiView(context: Context, private val animate: Boolean) : View(context) {
    private data class P(val x: Float, val y0: Float, val speed: Float, val size: Float, val spin: Float, val color: Int)

    private val colors = intArrayOf(
        SaarthiOverlayTheme.HIGHLIGHT_GOLD, SaarthiOverlayTheme.TERRACOTTA, 0xFFE8683A.toInt(),
        0xFFFFC46B.toInt(), 0xFFF4A78F.toInt(), 0xFF6F9A4E.toInt(),
    )
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private var particles: List<P> = emptyList()
    private var t = 0f
    private var animator: ValueAnimator? = null
    private val rect = RectF()

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        val rnd = Random(w * 31 + h)
        val d = resources.displayMetrics.density
        particles = List(PARTICLES) {
            P(
                x = rnd.nextFloat() * w,
                y0 = if (animate) -rnd.nextFloat() * h * 0.6f else rnd.nextFloat() * h * 0.45f,
                speed = h * (0.55f + rnd.nextFloat() * 0.6f),
                size = (5f + rnd.nextFloat() * 6f) * d,
                spin = rnd.nextFloat() * 360f,
                color = colors[rnd.nextInt(colors.size)],
            )
        }
        if (animate && animator == null) {
            animator = ValueAnimator.ofFloat(0f, 1f).apply {
                duration = FALL_MS
                interpolator = LinearInterpolator()
                addUpdateListener { t = it.animatedValue as Float; invalidate() }
                start()
            }
        }
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val fade = if (animate) (1f - ((t - 0.75f) / 0.25f).coerceIn(0f, 1f)) else 0.9f
        for (p in particles) {
            val y = p.y0 + p.speed * t
            if (y < -p.size || y > height + p.size) continue
            paint.color = p.color
            paint.alpha = (255 * fade).toInt()
            canvas.save()
            canvas.rotate(p.spin + 360f * t, p.x, y)
            rect.set(p.x - p.size / 2f, y - p.size / 4f, p.x + p.size / 2f, y + p.size / 4f)
            canvas.drawRect(rect, paint)
            canvas.restore()
        }
    }

    override fun onDetachedFromWindow() {
        animator?.cancel()
        animator = null
        super.onDetachedFromWindow()
    }

    companion object {
        /** Within the 60–100 particle range of the brief. */
        const val PARTICLES = 80
        const val FALL_MS = 2600L
    }
}

/**
 * The touchable part of the celebration: the flower, message and two buttons. Small and centred; it
 * is the only celebration surface that takes touches.
 */
class CelebrationPanel(context: Context) : LinearLayout(context) {
    private val density = resources.displayMetrics.density
    private val palette = OverlayColors.of(context)
    private val flower = SaarthiFlowerView(context)
    private val message = TextView(context)
    private val doneButton = Button(context)
    private val againButton = Button(context)

    init {
        orientation = VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        val pad = (20 * density).toInt()
        setPadding(pad, pad, pad, pad)
        background = GlassSurfaces.pane(density, 32f)
        elevation = 8 * density

        val size = (FLOWER_VIEW_DP * density).toInt()
        addView(flower, LayoutParams(size, size))
        post { flower.setMood(FlowerArt.Mood.DONE) }
        message.apply {
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 24f)
            setTextColor(palette.ink)
            gravity = Gravity.CENTER
            setPadding(0, (12 * density).toInt(), 0, (16 * density).toInt())
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_NONE
        }
        addView(message, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
        val row = LinearLayout(context).apply { orientation = HORIZONTAL; gravity = Gravity.CENTER }
        for (b in listOf(againButton, doneButton)) {
            val primary = b === doneButton
            b.isAllCaps = false
            b.setTextColor(if (primary) palette.primaryFg else palette.tonalFg)
            b.background = if (primary) GlassSurfaces.button(density, 28f) else GlassSurfaces.plainButton(density, 28f)
            b.stateListAnimator = null
            b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f)
            b.minHeight = (48 * density).toInt()
            b.minimumHeight = (48 * density).toInt()
            row.addView(b, LayoutParams(0, LayoutParams.MATCH_PARENT, 1f).apply {
                marginStart = (4 * density).toInt()
                marginEnd = (4 * density).toInt()
            })
        }
        addView(row, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
    }

    /** The same panel as a question: "Yes", or "Show me how again". It claims no success. */
    fun bindQuestion(text: String, lang: String, onYes: () -> Unit, onShowAgain: () -> Unit) {
        bind(text, lang, onYes, onShowAgain)
        doneButton.text = CelebrationText.yesLabel(lang)
        message.setOnClickListener(null)
        message.isClickable = false
        post { flower.setMood(FlowerArt.Mood.ASKING) }
    }

    fun bind(text: String, lang: String, onDone: () -> Unit, onShowAgain: () -> Unit) {
        message.text = text
        SaarthiFonts.apply(message, bold = true)
        doneButton.text = CelebrationText.doneLabel(lang)
        againButton.text = CelebrationText.showAgainLabel(lang)
        listOf(doneButton, againButton).forEach { SaarthiFonts.apply(it, bold = true) }
        doneButton.setOnClickListener { onDone() }
        againButton.setOnClickListener { onShowAgain() }
        message.setOnClickListener { onDone() }
    }

    /** TalkBack hears the message once, when the panel appears. */
    fun announceOnce(text: String) {
        announceForAccessibility(text)
    }

    private companion object {
        /** The flower is about half of this; the rest is room for its light and sparkles. */
        const val FLOWER_VIEW_DP = 144
    }
}
