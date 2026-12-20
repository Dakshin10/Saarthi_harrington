package ai.saarthi.overlay

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.view.View
import android.view.animation.DecelerateInterpolator
import android.view.animation.LinearInterpolator
import kotlin.math.PI
import kotlin.math.min
import kotlin.math.sin

/**
 * The animated Saarthi flower for windows over other apps; the twin of SaarthiBloom in the app.
 *
 * [flowerShare] is how much of the view the flower itself fills: rings, waves and petals need about
 * half of the view. With [aura] false (the small orb) only the flower is drawn. With "Remove
 * animations" on, it is drawn still.
 */
class SaarthiFlowerView(
    context: Context,
    private val flowerShare: Float = 0.48f,
    private val aura: Boolean = true,
) : View(context) {
    private var mood = FlowerArt.Mood.IDLE
    private var previous = FlowerArt.Mood.IDLE
    private var phase = 0f
    private var shift = 1f
    private var level = DEFAULT_LEVEL
    private var loop: ValueAnimator? = null
    private var change: ValueAnimator? = null
    private val bitmapPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)

    init {
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    fun setMood(next: FlowerArt.Mood) {
        if (next == mood) return
        previous = mood
        mood = next
        if (isAttachedToWindow) animateMood() else shift = 1f
        invalidate()
    }

    /** Live voice loudness, 0..1. Used only while listening. */
    fun setLevel(value: Float) {
        level = value.coerceIn(0f, 1f)
        invalidate()
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        startLoop()
    }

    override fun onDetachedFromWindow() {
        loop?.cancel()
        change?.cancel()
        loop = null
        change = null
        super.onDetachedFromWindow()
    }

    private fun animateMood() {
        change?.cancel()
        if (!ValueAnimator.areAnimatorsEnabled()) {
            shift = 1f
            return
        }
        change = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = SHIFT_MS
            interpolator = DecelerateInterpolator(1.6f)
            addUpdateListener {
                shift = it.animatedValue as Float
                invalidate()
            }
            start()
        }
        startLoop()
    }

    /** Floats for a while and then rests; while Saarthi listens or works it keeps moving. */
    private fun startLoop() {
        loop?.cancel()
        if (!ValueAnimator.areAnimatorsEnabled()) return
        loop = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = LOOP_MS
            interpolator = LinearInterpolator()
            repeatCount = when (mood) {
                FlowerArt.Mood.LISTENING, FlowerArt.Mood.THINKING -> ValueAnimator.INFINITE
                else -> REST_AFTER_LOOPS - 1
            }
            addUpdateListener {
                phase = it.animatedValue as Float
                invalidate()
            }
            start()
        }
    }

    override fun onDraw(canvas: Canvas) {
        val r = min(width, height) / 2f * flowerShare
        if (r <= 0f) return
        val t = (phase * 2 * PI).toFloat()
        canvas.save()
        canvas.translate(width / 2f, height / 2f)
        if (aura) {
            FlowerArt.drawGlow(canvas, r)
            if (shift < 1f && previous != mood) FlowerArt.drawAura(canvas, r, previous, phase, 1 - shift, 1f, level)
            FlowerArt.drawAura(canvas, r, mood, phase, if (previous == mood) 1f else shift, shift, level)
        }
        if (mood != FlowerArt.Mood.LISTENING) canvas.translate(0f, sin(t) * r * 0.03f)
        canvas.rotate(Math.toDegrees(sin(t) * (if (mood == FlowerArt.Mood.THINKING) 0.22 else 0.035)).toFloat())
        val pulse = pulse(t)
        canvas.scale(pulse, pulse)
        FlowerArt.drawFlower(canvas, r, bitmapPaint)
        canvas.restore()
    }

    private fun pulse(t: Float): Float = when (mood) {
        FlowerArt.Mood.LISTENING -> 1 + 0.03f * sin(t * 2) + 0.07f * level
        FlowerArt.Mood.ASKING -> 1 + 0.025f * sin(t * 2)
        FlowerArt.Mood.DONE -> 0.8f + 0.2f * shift
        FlowerArt.Mood.IDLE, FlowerArt.Mood.THINKING -> 1f
    }

    private companion object {
        const val LOOP_MS = 4_200L
        const val SHIFT_MS = 420L
        const val REST_AFTER_LOOPS = 5
        const val DEFAULT_LEVEL = 0.35f
    }
}
