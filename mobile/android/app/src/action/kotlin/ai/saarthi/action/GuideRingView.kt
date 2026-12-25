package ai.saarthi.action

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.view.View

/** A rounded frame around the control the user should tap. It covers the screen and takes no touches. */
@SuppressLint("ViewConstructor")
internal class GuideRingView(context: Context) : View(context) {
    private val density = resources.displayMetrics.density
    private var bounds: List<Float> = emptyList()
    private val rect = RectF()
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
    }

    fun mark(boundsNorm: List<Float>, color: Int) {
        bounds = boundsNorm
        ring.color = color
        invalidate()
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
        canvas.drawRoundRect(rect, radius, radius, outline)
        canvas.drawRoundRect(rect, radius, radius, ring)
    }

    private companion object {
        const val RING_DP = 5f
        const val OUTLINE_DP = 1.5f
        const val PAD_DP = 4f
        const val CORNER_DP = 14f
    }
}
