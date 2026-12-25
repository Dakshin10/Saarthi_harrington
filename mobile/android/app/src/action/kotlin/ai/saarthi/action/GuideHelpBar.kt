package ai.saarthi.action

import ai.saarthi.R
import ai.saarthi.action.core.SwipeWay
import ai.saarthi.overlay.GlassSurfaces
import android.animation.ObjectAnimator
import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout

/** The large "I can't find it" button and the microphone, while the user looks for an app. */
@SuppressLint("ViewConstructor")
internal class GuideHelpBar(kit: OverlayKit, helpLabel: String, talkLabel: String, onHelp: () -> Unit, onTalk: () -> Unit) :
    LinearLayout(kit.context) {
    private val resting = ColorStateList.valueOf(kit.palette.primary)
    private val hearing = ColorStateList.valueOf(kit.palette.danger)
    private val mic = ImageView(context).apply {
        setImageResource(R.drawable.ic_ctrl_mic)
        imageTintList = resting
        val pad = kit.dp(16)
        setPadding(pad, pad, pad, pad)
        background = GlassSurfaces.plainButton(kit.density, OverlayKit.BUTTON_RADIUS_DP)
        contentDescription = talkLabel
        isFocusable = true
        setOnClickListener { onTalk() }
    }

    init {
        orientation = HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        val side = kit.dp(RunDockView.GLOW_DP)
        setPadding(side, 0, side, 0)
        addView(kit.primaryButton(helpLabel, onHelp), LayoutParams(0, LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = kit.dp(12) })
        addView(mic, LayoutParams(kit.dp(OverlayKit.BUTTON_HEIGHT_DP), kit.dp(OverlayKit.BUTTON_HEIGHT_DP)))
    }

    fun setListening(listening: Boolean) {
        mic.imageTintList = if (listening) hearing else resting
    }
}

/** A large arrow that shows which way to swipe. It takes no touches. */
@SuppressLint("ViewConstructor")
internal class SwipeArrowView(context: Context, private val way: SwipeWay, private val arrowColor: Int) : View(context) {
    private val density = resources.displayMetrics.density
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }
    private var move: ObjectAnimator? = null

    init {
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (!ValueAnimator.areAnimatorsEnabled()) return
        move = ObjectAnimator.ofFloat(this, "shift", 0.5f, -0.5f).apply {
            duration = MOVE_MS
            repeatCount = ValueAnimator.INFINITE
            start()
        }
    }

    override fun onDetachedFromWindow() {
        move?.cancel()
        move = null
        super.onDetachedFromWindow()
    }

    private var shift = 0f

    @Suppress("unused") // driven by the animator
    fun setShift(value: Float) {
        shift = value
        invalidate()
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val size = (SIZE_DP * density).toInt()
        setMeasuredDimension(size, size)
    }

    override fun onDraw(canvas: Canvas) {
        val c = width / 2f
        val reach = width * 0.3f
        val head = width * 0.18f
        canvas.save()
        if (way == SwipeWay.LEFT) canvas.rotate(-90f, c, c)
        canvas.translate(0f, shift * width * 0.3f)
        val path = Path().apply {
            moveTo(c, c + reach)
            lineTo(c, c - reach)
            moveTo(c - head, c - reach + head)
            lineTo(c, c - reach)
            lineTo(c + head, c - reach + head)
        }
        for ((stroke, color) in listOf(OUTLINE_DP to Color.WHITE, LINE_DP to arrowColor)) {
            paint.strokeWidth = stroke * density
            paint.color = color
            canvas.drawPath(path, paint)
        }
        canvas.restore()
    }

    private companion object {
        const val SIZE_DP = 180
        const val LINE_DP = 12f
        const val OUTLINE_DP = 18f
        const val MOVE_MS = 1_200L
    }
}
