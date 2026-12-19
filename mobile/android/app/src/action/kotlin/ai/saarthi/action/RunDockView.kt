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
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView

/**
 * What the user sees while Saarthi works in another app. It starts as a small pill with the current
 * step and opens into a panel with the checklist from the second step on. Both keep their right end
 * free: the Stop button sits there, in a window of its own.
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

    private val flower = SaarthiFlowerView(context, flowerShare = FLOWER_SHARE)
    private val checklist = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL }
    private val status = line(16f)
    private val panel = buildPanel()
    private var shownRows: List<RunSteps.Row> = emptyList()

    init {
        clipChildren = false
        clipToPadding = false
        panel.visibility = GONE
        addView(panel, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT, Gravity.BOTTOM))
        addView(pill, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT, Gravity.BOTTOM))
    }

    private fun text(key: OverlayText.Key) = OverlayText.get(key, language)

    private fun line(sp: Float) = kit.label("", sp, color = kit.palette.inkMuted).apply {
        maxLines = MAX_LINES
        ellipsize = TextUtils.TruncateAt.END
    }

    /** [line] replaces the status line for a moment ("One moment."). */
    fun showRun(steps: RunSteps, line: String? = null) {
        if (!steps.worthListing) {
            pillFlower.setMood(FlowerArt.Mood.THINKING)
            setText(pillText, line ?: steps.current ?: text(OverlayText.Key.STARTING))
            return
        }
        flower.setMood(FlowerArt.Mood.THINKING)
        setText(status, line ?: text(OverlayText.Key.WORKING))
        bindRows(steps.rows(text(OverlayText.Key.WILL_ASK)))
        if (panel.visibility == VISIBLE) return
        pill.visibility = GONE
        panel.visibility = VISIBLE
        slideIn(panel)
    }

    /** The last word of the run, as a pill. Sparkles when the task is done. */
    fun showEnd(line: String, success: Boolean) {
        pillWords.setPadding(0, 0, kit.dp(16), 0)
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

    private fun buildPanel(): View {
        val sheet = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(kit.dp(12), kit.dp(FLOWER_DP / 2 + 28), kit.dp(12), kit.dp(12))
            addView(kit.label(text(OverlayText.Key.BANNER), 22f, bold = true).apply { gravity = Gravity.CENTER }, wide())
            addView(checklist, wide().apply { setMargins(kit.dp(14), kit.dp(12), kit.dp(14), kit.dp(16)) })
            addView(statusRow(), wide())
        }
        return FrameLayout(context).apply {
            clipChildren = false
            addView(
                glowing(sheet, PANEL_RADIUS_DP),
                LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT).apply { topMargin = kit.dp(SHEET_TOP_DP) },
            )
            addView(flower, LayoutParams(kit.dp(FLOWER_VIEW_DP), kit.dp(FLOWER_VIEW_DP), Gravity.TOP or Gravity.CENTER_HORIZONTAL))
        }
    }

    private fun statusRow() = LinearLayout(context).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = kit.dp(64)
        background = GlassSurfaces.pane(kit.density, 32f)
        setPadding(kit.dp(18), kit.dp(8), kit.dp(STOP_ROOM_DP), kit.dp(8))
        val mark = LinearLayout.LayoutParams(kit.dp(26), kit.dp(26)).apply { marginEnd = kit.dp(12) }
        addView(WaveMarkView(context, kit.palette.primary), mark)
        addView(status, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
    }

    private fun bindRows(rows: List<RunSteps.Row>) {
        if (rows == shownRows) return
        shownRows = rows
        checklist.removeAllViews()
        rows.forEachIndexed { i, row -> checklist.addView(rowView(row, i == 0, i == rows.lastIndex), wide()) }
    }

    private fun rowView(row: RunSteps.Row, first: Boolean, last: Boolean) = LinearLayout(context).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        addView(
            StepMarkView(context, row.mark, first, last),
            LinearLayout.LayoutParams(kit.dp(StepMarkView.SIZE_DP), LinearLayout.LayoutParams.MATCH_PARENT),
        )
        val color = if (row.mark == RunSteps.Mark.PENDING) kit.palette.inkMuted else kit.palette.ink
        val label = kit.label(row.label, 18f, bold = row.mark == RunSteps.Mark.CURRENT, color = color).apply {
            minHeight = kit.dp(40)
            gravity = Gravity.CENTER_VERTICAL
            maxLines = 2
            ellipsize = TextUtils.TruncateAt.END
        }
        addView(label, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = kit.dp(14) })
    }

    private fun glowing(content: View, radiusDp: Float): View = FrameLayout(context).apply {
        clipChildren = false
        background = GlassSurfaces.sheet(kit.density, radiusDp, GLOW_DP.toFloat())
        val glow = kit.dp(GLOW_DP)
        setPadding(glow, glow, glow, glow)
        addView(content, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
    }

    private fun wide() = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)

    companion object {
        /** Border around every surface in which its light fades out. */
        const val GLOW_DP = 18

        /** From the window's edge to the Stop button's window, in the pill and in the panel alike. */
        const val STOP_EDGE_DP = GLOW_DP + 12 - StopButtonView.INSET_DP

        /** The flower, and the view around it that has room for its rings. */
        const val FLOWER_DP = 104
        const val FLOWER_VIEW_DP = 208
        const val FLOWER_SHARE = FLOWER_DP / FLOWER_VIEW_DP.toFloat()

        /** Half of the flower stands out above the panel. */
        const val SHEET_TOP_DP = FLOWER_VIEW_DP / 2 - GLOW_DP

        private const val PILL_FLOWER_SHARE = 0.62f
        private const val PILL_HEIGHT_DP = 88
        private const val PANEL_RADIUS_DP = 40f
        private const val STOP_ROOM_DP = 78
        private const val MAX_LINES = 3
        private const val ENTER_MS = 320L
    }
}
