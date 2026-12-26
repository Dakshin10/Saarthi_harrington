package ai.saarthi.action

import ai.saarthi.overlay.FlowerArt
import ai.saarthi.overlay.GlassSurfaces
import ai.saarthi.overlay.SaarthiFlowerView
import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.os.Build
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.LinearLayout

/** A glowing card with the flower standing half out of its top edge. [ActionCards] fills it. */
@SuppressLint("ViewConstructor")
internal class FlowerCardView(private val kit: OverlayKit, mood: FlowerArt.Mood) : FrameLayout(kit.context) {
    private val flower = SaarthiFlowerView(context, flowerShare = FLOWER_SHARE)
    private val content = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(kit.dp(18), kit.dp(FLOWER_DP / 2 + 20), kit.dp(18), kit.dp(18))
    }

    /** Called when the user presses Back (only for a card that takes the keyboard). */
    var onBack: (() -> Unit)? = null

    init {
        clipChildren = false
        val glow = kit.dp(RunDockView.GLOW_DP)
        val sheet = FrameLayout(context).apply {
            background = GlassSurfaces.sheet(kit.density, RADIUS_DP, RunDockView.GLOW_DP.toFloat())
            setPadding(glow, glow, glow, glow)
            addView(content, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
        }
        val below = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
        addView(sheet, below.apply { topMargin = kit.dp(SHEET_TOP_DP) })
        val size = kit.dp(FLOWER_VIEW_DP)
        addView(flower, LayoutParams(size, size, Gravity.TOP or Gravity.CENTER_HORIZONTAL))
        post { flower.setMood(mood) }
    }

    fun title(value: String) {
        val view = kit.label(value, 24f, bold = true).apply { gravity = Gravity.CENTER }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            view.isAccessibilityHeading = true
            accessibilityPaneTitle = value
        }
        add(view, 0)
    }

    /** Adds [view] across the card, [gapDp] below what is there. */
    fun add(view: View, gapDp: Int) = content.addView(view, wide().apply { topMargin = kit.dp(gapDp) })

    /** "No" on the left and "Yes" on the right; with large text, "Yes" above "No". */
    fun buttons(no: View, yes: View) {
        val row = LinearLayout(context)
        if (kit.bigText) {
            row.orientation = LinearLayout.VERTICAL
            row.addView(yes, wide())
            row.addView(no, wide().apply { topMargin = kit.dp(12) })
        } else {
            row.addView(no, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 7f).apply { marginEnd = kit.dp(14) })
            row.addView(yes, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 8f))
        }
        add(row, 20)
    }

    fun slideIn() {
        if (!ValueAnimator.areAnimatorsEnabled()) return
        alpha = 0f
        translationY = kit.dp(36).toFloat()
        animate().alpha(1f).translationY(0f).setDuration(ENTER_MS).start()
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val back = onBack
        if (back == null || event.keyCode != KeyEvent.KEYCODE_BACK) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_UP) back()
        return true
    }

    private fun wide() = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)

    private companion object {
        /** The flower, the view around it that has room for its rings, and the half that stands out. */
        const val FLOWER_DP = 104
        const val FLOWER_VIEW_DP = 208
        const val FLOWER_SHARE = FLOWER_DP / FLOWER_VIEW_DP.toFloat()
        const val SHEET_TOP_DP = FLOWER_VIEW_DP / 2 - RunDockView.GLOW_DP
        const val RADIUS_DP = 36f
        const val ENTER_MS = 320L
    }
}
