package ai.saarthi.action

import ai.saarthi.action.core.OverlayText
import ai.saarthi.action.core.RunSteps
import ai.saarthi.overlay.FlowerArt
import ai.saarthi.overlay.GlassSurfaces
import ai.saarthi.overlay.SaarthiFlowerView
import ai.saarthi.overlay.SaarthiFonts
import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView

/**
 * What the user sees while Saarthi works in another app: a small bar with the current step, never
 * more, so that the page stays in view. Its right end stays free: the Stop button sits there, in a
 * window of its own.
 */
@SuppressLint("ViewConstructor")
internal class RunDockView(private val kit: OverlayKit, private val language: String) : FrameLayout(kit.context) {
    private val pillFlower = SaarthiFlowerView(context, flowerShare = PILL_FLOWER_SHARE)
    private val pillText = line(17f)
    private val pillWords = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(0, 0, kit.dp(STOP_ROOM_DP), 0)
        addView(kit.label(text(OverlayText.Key.NAME), 21f, bold = true))
        addView(pillText)
    }
    private val pill = buildPill()

    init {
        clipChildren = false
        clipToPadding = false
        addView(pill, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT, Gravity.BOTTOM))
    }

    private fun text(key: OverlayText.Key) = OverlayText.get(key, language)

    private fun line(sp: Float) = kit.label("", sp, color = kit.palette.inkMuted).apply {
        maxLines = MAX_LINES
        ellipsize = TextUtils.TruncateAt.END
    }

    /** [line] replaces the status line for a moment ("One moment."). */
    fun showRun(steps: RunSteps, line: String? = null) {
        pillFlower.setMood(FlowerArt.Mood.THINKING)
        setText(pillText, line ?: steps.current ?: text(OverlayText.Key.STARTING))
    }

    /** The last word of the run, as a pill. Sparkles when the task is done. */
    fun showEnd(line: String, success: Boolean) {
        pillWords.setPadding(0, 0, kit.dp(16), 0)
        pillText.maxLines = MAX_END_LINES
        pillFlower.setMood(if (success) FlowerArt.Mood.DONE else FlowerArt.Mood.IDLE)
        setText(pillText, line)
        slideIn(pill)
    }

    private fun setText(view: TextView, value: String) {
        view.text = value
        SaarthiFonts.apply(view, bold = false)
    }

    private fun slideIn(view: View) {
        if (!ValueAnimator.areAnimatorsEnabled()) return
        view.alpha = 0f
        view.translationY = kit.dp(28).toFloat()
        view.animate().alpha(1f).translationY(0f).setDuration(ENTER_MS).start()
    }

    private fun buildPill(): View {
        val row = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = kit.dp(PILL_HEIGHT_DP)
            setPadding(kit.dp(8), kit.dp(8), kit.dp(12), kit.dp(8))
            clipChildren = false
            clipToPadding = false
            addView(pillFlower, LinearLayout.LayoutParams(kit.dp(72), kit.dp(72)).apply { marginEnd = kit.dp(12) })
            addView(pillWords, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        }
        return glowing(row, PILL_HEIGHT_DP / 2f)
    }

    private fun glowing(content: View, radiusDp: Float): View = FrameLayout(context).apply {
        clipChildren = false
        background = GlassSurfaces.sheet(kit.density, radiusDp, GLOW_DP.toFloat())
        val glow = kit.dp(GLOW_DP)
        setPadding(glow, glow, glow, glow)
        addView(content, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
    }

    companion object {
        /** Border around every surface in which its light fades out. */
        const val GLOW_DP = 18

        /** From the window's edge to the Stop button's window, at the end of the bar. */
        const val STOP_EDGE_DP = GLOW_DP + 12 - StopButtonView.INSET_DP

        private const val PILL_FLOWER_SHARE = 0.62f
        private const val PILL_HEIGHT_DP = 88
        private const val STOP_ROOM_DP = 78
        private const val MAX_LINES = 4 // a step of the guide is read to its end; the bar grows with it
        private const val MAX_END_LINES = 4 // what is left for the user to do is never cut off
        private const val ENTER_MS = 320L
    }
}
