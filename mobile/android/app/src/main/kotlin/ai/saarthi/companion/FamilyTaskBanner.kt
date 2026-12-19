package ai.saarthi.companion

import ai.saarthi.MainActivity
import ai.saarthi.overlay.GlassSurfaces
import ai.saarthi.overlay.SaarthiFonts
import ai.saarthi.overlay.SaarthiTokens
import android.content.Context
import android.content.Intent
import android.graphics.PixelFormat
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/** A38: the "a family lesson is waiting" banner over other apps. */
interface TaskBanner {
    data class Text(val title: String, val line: String, val open: String, val later: String)

    /** False when it cannot show (no overlay permission). */
    fun show(text: Text): Boolean

    fun hide()
}

/**
 * The banner as an app overlay (the overlay permission Saarthi already holds for its bubble).
 * Open brings Saarthi to the front, where the usual invite asks yes or no; Later only closes the
 * banner. It never touches other apps and closes by itself after [EXPIRY_MS].
 */
class OverlayTaskBanner(private val app: Context) : TaskBanner {
    private val main = Handler(Looper.getMainLooper())
    private val windowManager = app.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    private var view: View? = null
    private val expire = Runnable { hide() }

    override fun show(text: TaskBanner.Text): Boolean {
        if (!Settings.canDrawOverlays(app)) return false
        main.post {
            removeView()
            view = card(text).also { windowManager.addView(it, params()) }
            main.removeCallbacks(expire)
            main.postDelayed(expire, EXPIRY_MS)
        }
        return true
    }

    override fun hide() {
        main.post {
            main.removeCallbacks(expire)
            removeView()
        }
    }

    private fun removeView() {
        view?.let { runCatching { windowManager.removeView(it) } }
        view = null
    }

    private fun openSaarthi() {
        hide()
        val intent = Intent(app, MainActivity::class.java).addFlags(
            Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT,
        )
        runCatching { app.startActivity(intent) }
    }

    private fun card(text: TaskBanner.Text): View {
        val dp = app.resources.displayMetrics.density
        val pad = ((SHEET_INSET_DP + 18) * dp).toInt()
        return LinearLayout(app).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
            background = GlassSurfaces.sheet(dp, 32f, SHEET_INSET_DP.toFloat())
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
            addView(label(text.title, 18f, bold = true))
            addView(label(text.line, 20f, bold = false))
            val row = LinearLayout(app).apply {
                orientation = LinearLayout.HORIZONTAL
                setPadding(0, (16 * dp).toInt(), 0, 0)
            }
            row.addView(button(text.later, dp, primary = false) { hide() })
            row.addView(button(text.open, dp, primary = true) { openSaarthi() })
            addView(row)
        }
    }

    private fun label(value: String, sp: Float, bold: Boolean) = TextView(app).apply {
        text = value
        textSize = sp
        setTextColor(if (bold) SaarthiTokens.LIGHT.ink else SaarthiTokens.LIGHT.inkMuted)
        SaarthiFonts.apply(this, bold)
    }

    private fun button(value: String, dp: Float, primary: Boolean, onTap: () -> Unit) = Button(app).apply {
        text = value
        textSize = 20f
        isAllCaps = false
        minHeight = (56 * dp).toInt()
        setTextColor(if (primary) SaarthiTokens.LIGHT.onPrimary else SaarthiTokens.LIGHT.ink)
        SaarthiFonts.apply(this, bold = true)
        stateListAnimator = null
        background = if (primary) GlassSurfaces.button(dp, 28f) else GlassSurfaces.plainButton(dp, 28f)
        layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
            if (primary) marginStart = (12 * dp).toInt()
        }
        setOnClickListener { onTap() }
    }

    private fun params() = WindowManager.LayoutParams(
        WindowManager.LayoutParams.MATCH_PARENT,
        WindowManager.LayoutParams.WRAP_CONTENT,
        WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
        PixelFormat.TRANSLUCENT,
    ).apply {
        gravity = Gravity.TOP
        y = (48 * app.resources.displayMetrics.density).toInt()
    }

    companion object {
        const val EXPIRY_MS = 10 * 60 * 1000L

        /** Border around the card in which its light fades out. */
        private const val SHEET_INSET_DP = 14
    }
}
