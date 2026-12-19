package ai.saarthi.overlay

import android.graphics.Canvas
import android.graphics.ColorFilter
import android.graphics.LinearGradient
import android.graphics.Outline
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import kotlin.math.min

/**
 * The soft, glowing surfaces of Saarthi's windows over other apps. Same values as
 * lib/core/saarthi_glass.dart in the app: change both together.
 */
object GlassSurfaces {
    val PANE = intArrayOf(0xFFFEF8F4.toInt(), 0xFFFBF0EA.toInt())
    val SHEET = intArrayOf(0xFFFEF6F0.toInt(), 0xFFFFF0E2.toInt(), 0xFFFDEBD8.toInt())

    private val BACKDROP = intArrayOf(0xFFFBF4EE.toInt(), 0xFFF8ECE5.toInt(), 0xFFFAF2EB.toInt())

    /** Main button, top to bottom. White text on it is at least 4.5:1. */
    val BUTTON = intArrayOf(0xFFBE572E.toInt(), 0xFFA8461F.toInt())

    val RIM = 0xE6FFFFFF.toInt()
    const val SHADOW_RGB = 0xB4664A
    const val GLOW_RGB = 0xFFB27A

    /** A card or pill: light edge, barely-there gradient, soft shadow inside an [insetDp] border. */
    fun pane(density: Float, radiusDp: Float, insetDp: Float = 0f): Drawable = SoftSurface(
        colors = PANE,
        radius = radiusDp * density,
        rim = RIM,
        rimWidth = 1.4f * density,
        inset = insetDp * density,
        shadow = FlowerArt.withAlpha(SHADOW_RGB, 0.28f),
        shadowDy = 3f * density,
    )

    /** A raised card: warm gradient with light spilling out around it, inside an [insetDp] border. */
    fun sheet(density: Float, radiusDp: Float, insetDp: Float): Drawable = SoftSurface(
        colors = SHEET,
        radius = radiusDp * density,
        rim = RIM,
        rimWidth = 2f * density,
        inset = insetDp * density,
        shadow = FlowerArt.withAlpha(GLOW_RGB, 0.95f),
        shadowDy = 0f,
    )

    /** Second button next to [button]: light, with a thin outline. */
    fun plainButton(density: Float, radiusDp: Float): Drawable = GradientDrawable().apply {
        cornerRadius = radiusDp * density
        setColor(SaarthiTokens.LIGHT.surface)
        setStroke(density.toInt().coerceAtLeast(1), SaarthiTokens.LIGHT.outline)
    }

    /** A whole screen, as behind every page of the app. */
    fun backdrop(): Drawable = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, BACKDROP)

    fun button(density: Float, radiusDp: Float): Drawable = SoftSurface(
        colors = BUTTON,
        radius = radiusDp * density,
        rim = 0,
        rimWidth = 0f,
        inset = 0f,
        shadow = 0,
        shadowDy = 0f,
    )
}

/** Rounded rectangle with a top-to-bottom gradient, a light edge and a blurred shadow or glow. */
class SoftSurface(
    private val colors: IntArray,
    private val radius: Float,
    private val rim: Int,
    private val rimWidth: Float,
    private val inset: Float,
    private val shadow: Int,
    private val shadowDy: Float,
) : Drawable() {
    private val body = Paint(Paint.ANTI_ALIAS_FLAG)
    private val edge = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = rimWidth
        color = rim
    }
    private val box = RectF()

    override fun onBoundsChange(bounds: Rect) {
        box.set(bounds)
        box.inset(inset, inset)
        body.shader = LinearGradient(0f, box.top, 0f, box.bottom, colors, null, Shader.TileMode.CLAMP)
        // The blur fades out just inside the border. Before Android 9 it is skipped by the system.
        if (inset > 0f && shadow != 0) body.setShadowLayer(inset * 0.8f, 0f, shadowDy, shadow)
    }

    private fun corner() = min(radius, min(box.width(), box.height()) / 2)

    override fun draw(canvas: Canvas) {
        val c = corner()
        canvas.drawRoundRect(box, c, c, body)
        if (rimWidth <= 0f) return
        val half = rimWidth / 2
        canvas.drawRoundRect(box.left + half, box.top + half, box.right - half, box.bottom - half, c - half, c - half, edge)
    }

    override fun getOutline(outline: Outline) {
        outline.setRoundRect(box.left.toInt(), box.top.toInt(), box.right.toInt(), box.bottom.toInt(), corner())
    }

    override fun setAlpha(alpha: Int) {
        body.alpha = alpha
        edge.alpha = alpha * (rim ushr 24) / 255
        invalidateSelf()
    }

    override fun setColorFilter(filter: ColorFilter?) {
        body.colorFilter = filter
        invalidateSelf()
    }

    @Deprecated("Deprecated in Java")
    override fun getOpacity(): Int = PixelFormat.TRANSLUCENT
}
