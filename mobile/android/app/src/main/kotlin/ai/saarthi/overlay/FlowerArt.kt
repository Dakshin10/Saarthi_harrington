package ai.saarthi.overlay

import android.graphics.Bitmap
import android.graphics.BlurMaskFilter
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Shader
import android.util.LruCache
import kotlin.math.PI
import kotlin.math.ceil
import kotlin.math.sin

/**
 * The Saarthi flower and what is drawn around it, the same as lib/core/saarthi_flower.dart in the
 * app: change both together. Everything is drawn around the canvas origin for a flower of radius r.
 */
object FlowerArt {
    /** What the flower is doing. One picture per state. */
    enum class Mood { IDLE, LISTENING, THINKING, ASKING, DONE }

    /** [degrees] clockwise from the top; [colors] at the base, the middle and the tip. */
    private class Petal(val degrees: Float, val light: Boolean, vararg val colors: Int)

    // Back to front, so the light petals overlap the deep ones.
    private val petals = listOf(
        Petal(302f, true, 0xFFF59B35.toInt(), 0xFFFBC777.toInt(), 0xFFFFE0A4.toInt()),
        Petal(60f, false, 0xFFD96322.toInt(), 0xFFD57C55.toInt(), 0xFFDC9474.toInt()),
        Petal(156f, false, 0xFFDF6A1E.toInt(), 0xFFCB5A2C.toInt(), 0xFFC4623F.toInt()),
        Petal(256f, false, 0xFFE67322.toInt(), 0xFFC9562B.toInt(), 0xFFC56A4D.toInt()),
        Petal(4f, false, 0xFFF0802A.toInt(), 0xFFDA662F.toInt(), 0xFFD27650.toInt()),
        Petal(203f, true, 0xFFF39A45.toInt(), 0xFFF8B57E.toInt(), 0xFFFAC79C.toInt()),
        Petal(102f, true, 0xFFF1913A.toInt(), 0xFFF7AC6E.toInt(), 0xFFFAC394.toInt()),
    )

    private const val GOLDEN_LIGHT = 0xFFE0A6
    private const val TERRACOTTA = 0xE07B3C
    private const val SHADOW = 0x8A3414
    private const val AURA_PEACH = 0xEBA88A
    private const val WHITE = 0xFFFFFF
    private const val SPARKLE = 0xF5B27A

    /** The bitmap is this much larger than the flower, so its shadow is not cut off. */
    private const val MARGIN = 1.2f
    private const val MAX_SIZES = 6
    private const val MAX_BITMAP_PX = 1400

    private val bitmaps = LruCache<Int, Bitmap>(MAX_SIZES)

    fun withAlpha(rgb: Int, alpha: Float): Int =
        ((alpha.coerceIn(0f, 1f) * 255).toInt() shl 24) or (rgb and 0xFFFFFF)

    /** The finished flower. Its soft shadows are slow to paint, so it is drawn once per size. */
    fun drawFlower(canvas: Canvas, r: Float, paint: Paint) {
        if (r <= 0f) return
        val px = ceil(r * 2 * MARGIN).toInt().coerceIn(1, MAX_BITMAP_PX)
        val bitmap = bitmaps.get(px) ?: render(px).also { bitmaps.put(px, it) }
        val half = r * MARGIN
        canvas.save()
        canvas.scale(half * 2 / px, half * 2 / px)
        canvas.drawBitmap(bitmap, -px / 2f, -px / 2f, paint)
        canvas.restore()
    }

    private fun render(px: Int): Bitmap {
        val bitmap = Bitmap.createBitmap(px, px, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        canvas.translate(px / 2f, px / 2f)
        val r = px / 2f / MARGIN
        for (petal in petals) {
            canvas.save()
            canvas.rotate(petal.degrees)
            drawPetal(canvas, r, petal)
            canvas.restore()
        }
        drawCentre(canvas, r)
        return bitmap
    }

    private fun fill(color: Int, blur: Float = 0f) = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        this.color = color
        if (blur > 0f) maskFilter = BlurMaskFilter(blur, BlurMaskFilter.Blur.NORMAL)
    }

    private fun drawPetal(canvas: Canvas, r: Float, petal: Petal) {
        val len = r * 0.98f
        val wid = r * 0.62f
        val path = petalPath(len, wid)
        canvas.drawPath(Path(path).apply { offset(r * 0.015f, r * 0.03f) }, fill(withAlpha(SHADOW, 0.35f), r * 0.09f))
        canvas.drawPath(
            path,
            Paint(Paint.ANTI_ALIAS_FLAG).apply {
                shader = LinearGradient(0f, 0f, 0f, -len, petal.colors, floatArrayOf(0.05f, 0.55f, 1f), Shader.TileMode.CLAMP)
            },
        )
        canvas.save()
        canvas.clipPath(path)
        // Round volume: a darker far edge and a soft light near the tip.
        val edge = fill(withAlpha(SHADOW, if (petal.light) 0.14f else 0.26f), r * 0.1f).apply {
            style = Paint.Style.STROKE
            strokeWidth = r * 0.11f
        }
        canvas.drawPath(Path(path).apply { offset(-wid * 0.05f, -len * 0.02f) }, edge)
        val cx = -wid * 0.08f
        val cy = -len * 0.74f
        canvas.drawOval(
            cx - wid * 0.25f, cy - len * 0.17f, cx + wid * 0.25f, cy + len * 0.17f,
            fill(withAlpha(WHITE, if (petal.light) 0.3f else 0.16f), r * 0.14f),
        )
        canvas.restore()
        // Light caught on the edge.
        canvas.drawPath(
            path,
            Paint(Paint.ANTI_ALIAS_FLAG).apply {
                style = Paint.Style.STROKE
                strokeWidth = r * 0.016f
                shader = LinearGradient(
                    0f, 0f, 0f, -len,
                    intArrayOf(
                        withAlpha(GOLDEN_LIGHT, 0.95f),
                        withAlpha(GOLDEN_LIGHT, if (petal.light) 0.55f else 0.1f),
                        withAlpha(GOLDEN_LIGHT, 0f),
                    ),
                    floatArrayOf(0f, 0.5f, 0.95f),
                    Shader.TileMode.CLAMP,
                )
            },
        )
    }

    private fun drawCentre(canvas: Canvas, r: Float) {
        val cr = r * 0.185f
        canvas.drawCircle(0f, r * 0.02f, cr * 1.08f, fill(withAlpha(SHADOW, 0.4f), r * 0.07f))
        val ball = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            shader = RadialGradient(
                -cr * 0.25f, -cr * 0.45f, cr * 1.9f,
                intArrayOf(0xFFF9B878.toInt(), 0xFFE98A45.toInt(), 0xFFD86A22.toInt()),
                null,
                Shader.TileMode.CLAMP,
            )
        }
        canvas.drawCircle(0f, 0f, cr, ball)
    }

    /** White light behind the flower and a warm shadow under it. */
    fun drawGlow(canvas: Canvas, r: Float) {
        fun glow(y: Float, radius: Float, rgb: Int, alpha: Float) = canvas.drawCircle(
            0f, y, radius,
            Paint(Paint.ANTI_ALIAS_FLAG).apply {
                shader = RadialGradient(0f, y, radius, withAlpha(rgb, alpha), withAlpha(rgb, 0f), Shader.TileMode.CLAMP)
            },
        )
        glow(r * 0.72f, r * 0.95f, TERRACOTTA, 0.34f)
        glow(-r * 0.2f, r * 1.5f, 0xFFF6EA, 0.95f)
    }

    /**
     * Rings, sound waves, petals or sparkles for [mood]. [phase] 0..1 is the loop, [alpha] fades
     * the look in and out, [shift] 0..1 is how far the mood has settled in.
     */
    fun drawAura(canvas: Canvas, r: Float, mood: Mood, phase: Float, alpha: Float, shift: Float, level: Float) {
        if (alpha <= 0f) return
        val t = (phase * 2 * PI).toFloat()
        when (mood) {
            Mood.LISTENING -> {
                ring(canvas, r * 1.32f, alpha, r * 0.022f)
                ring(canvas, r * 1.62f, alpha * 0.6f, r * 0.016f)
                waves(canvas, r, t, alpha, level)
            }
            Mood.THINKING -> for (i in 0 until 3) {
                val p = (phase * 2 + i / 3f) % 1f
                ring(canvas, r * (1.08f + 0.8f * p), alpha * sin(p * PI).toFloat(), r * 0.02f)
            }
            Mood.ASKING -> burst(canvas, r, t, alpha, shift)
            Mood.DONE -> sparkles(canvas, r, t, alpha)
            Mood.IDLE -> Unit
        }
    }

    private fun ring(canvas: Canvas, radius: Float, alpha: Float, width: Float) {
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
        p.strokeWidth = width * 2
        p.color = withAlpha(AURA_PEACH, 0.3f * alpha)
        canvas.drawCircle(0f, 0f, radius + width, p)
        p.strokeWidth = width
        p.color = withAlpha(WHITE, 0.9f * alpha)
        canvas.drawCircle(0f, 0f, radius, p)
    }

    /** Crescents on both sides. They move outwards and grow with the voice. */
    private fun waves(canvas: Canvas, r: Float, t: Float, alpha: Float, loud: Float) {
        for (i in 0 until 3) {
            val wave = 0.5f + 0.5f * sin(t * 2 - i * 1.1f)
            val x = r * (1.72f + 0.3f * i + 0.06f * wave + 0.1f * loud)
            val half = r * (0.62f - 0.14f * i) * (0.85f + 0.3f * loud)
            val thick = r * (0.13f - 0.03f * i)
            val paint = fill(withAlpha(if (i == 1) WHITE else AURA_PEACH, alpha * (0.75f - 0.18f * i) * (0.45f + 0.55f * wave)))
            for (side in floatArrayOf(-1f, 1f)) {
                val path = Path()
                path.moveTo(side * (x - half * 0.42f), -half)
                path.quadTo(side * (x + thick + half * 0.16f), 0f, side * (x - half * 0.42f), half)
                path.quadTo(side * (x - thick + half * 0.16f), 0f, side * (x - half * 0.42f), -half)
                canvas.drawPath(path, paint)
            }
        }
    }

    private val burstPetals = listOf(
        -80f to 0.34f, -52f to 0.56f, -19f to 0.64f, 19f to 0.64f, 50f to 0.54f, 79f to 0.32f,
    )

    /** Petals opening out above the flower. */
    private fun burst(canvas: Canvas, r: Float, t: Float, alpha: Float, shift: Float) {
        burstPetals.forEachIndexed { i, (degrees, length) ->
            val wave = 0.5f + 0.5f * sin(t * 2 + i * 1.3f)
            val from = r * (1.12f + 0.14f * wave) * (0.8f + 0.2f * shift)
            val len = r * length
            canvas.save()
            canvas.rotate(degrees)
            canvas.translate(0f, -from)
            val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                shader = LinearGradient(
                    0f, 0f, 0f, -len,
                    withAlpha(0xFFE3C4, 0.7f * alpha), withAlpha(0xF5A676, (0.7f + 0.3f * wave) * alpha),
                    Shader.TileMode.CLAMP,
                )
            }
            canvas.drawPath(petalPath(len, len * 0.46f), paint)
            canvas.restore()
        }
    }

    private val sparkleSpots = listOf(
        Triple(1.06f, -0.82f, 0.24f), Triple(-1.02f, 0.72f, 0.2f), Triple(1.2f, 0.42f, 0.12f),
    )

    private fun sparkles(canvas: Canvas, r: Float, t: Float, alpha: Float) {
        sparkleSpots.forEachIndexed { i, (x, y, size) ->
            val twinkle = 0.7f + 0.3f * sin(t * 3 + i * 2f)
            canvas.drawPath(sparklePath(x * r, y * r, size * r * twinkle), fill(withAlpha(SPARKLE, alpha * twinkle)))
        }
    }

    /** A petal with its narrow end at the origin and its round tip at (0, -[l]). */
    fun petalPath(l: Float, w: Float): Path = Path().apply {
        moveTo(0f, 0f)
        cubicTo(-w * 0.16f, -l * 0.2f, -w * 0.5f, -l * 0.4f, -w * 0.5f, -l * 0.67f)
        cubicTo(-w * 0.5f, -l * 0.89f, -w * 0.27f, -l, 0f, -l)
        cubicTo(w * 0.27f, -l, w * 0.5f, -l * 0.89f, w * 0.5f, -l * 0.67f)
        cubicTo(w * 0.5f, -l * 0.4f, w * 0.16f, -l * 0.2f, 0f, 0f)
        close()
    }

    /** A four-pointed star. */
    private fun sparklePath(x: Float, y: Float, s: Float): Path = Path().apply {
        val d = s * 0.14f
        moveTo(x, y - s)
        quadTo(x + d, y - d, x + s, y)
        quadTo(x + d, y + d, x, y + s)
        quadTo(x - d, y + d, x - s, y)
        quadTo(x - d, y - d, x, y - s)
        close()
    }
}
