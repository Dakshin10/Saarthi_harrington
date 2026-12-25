package ai.saarthi.action

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.View
import ai.saarthi.overlay.SpotlightGeometry

/**
 * A rounded frame around the control the user should tap, with the rest of the page dimmed so that the
 * control stands out. It covers the screen and takes no touches.
 */
@SuppressLint("ViewConstructor")
internal class GuideRingView(context: Context) : View(context) {
    private val density = resources.displayMetrics.density
    private var bounds: List<Float> = emptyList()
    private var dim = false
    private val rect = RectF()
    private val around = Path().apply { fillType = Path.FillType.EVEN_ODD }
    private val shade = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = SpotlightGeometry.scrimColor() }
    private val outline = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = (RING_DP + 2 * OUTLINE_DP) * density
        color = Color.WHITE
    }
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = RING_DP * density
    }

    init {
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        visibility = GONE
    }

    val marking: Boolean get() = visibility == VISIBLE

    /** [dim]: darken the page around the control. Not while typing, when the keyboard is needed too. */
    fun mark(boundsNorm: List<Float>, color: Int, dim: Boolean) {
        bounds = boundsNorm
        ring.color = color
        this.dim = dim
        if (!marking) {
            visibility = VISIBLE
            alpha = 0f
            animate().alpha(1f).setDuration(FADE_MS).start()
        }
        invalidate()
    }

    fun clear() {
        animate().cancel()
        visibility = GONE
    }

    override fun onDraw(canvas: Canvas) {
        if (bounds.size != 4) return
        val pad = PAD_DP * density
        val edge = (RING_DP / 2 + OUTLINE_DP) * density
        rect.set(
            (bounds[0] * width - pad).coerceAtLeast(edge),
            (bounds[1] * height - pad).coerceAtLeast(edge),
            (bounds[2] * width + pad).coerceAtMost(width - edge),
            (bounds[3] * height + pad).coerceAtMost(height - edge),
        )
        val radius = CORNER_DP * density
        if (dim) {
            around.rewind()
            around.fillType = Path.FillType.EVEN_ODD
            around.addRect(0f, 0f, width.toFloat(), height.toFloat(), Path.Direction.CW)
            around.addRoundRect(rect, radius, radius, Path.Direction.CW)
            canvas.drawPath(around, shade)
        }
        canvas.drawRoundRect(rect, radius, radius, outline)
        canvas.drawRoundRect(rect, radius, radius, ring)
    }

    private companion object {
        const val RING_DP = 5f
        const val OUTLINE_DP = 1.5f
        const val PAD_DP = 4f
        const val CORNER_DP = 14f
        const val FADE_MS = 180L
    }
}
