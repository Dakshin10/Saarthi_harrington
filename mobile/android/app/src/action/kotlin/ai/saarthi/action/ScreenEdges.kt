package ai.saarthi.action

import android.annotation.SuppressLint
import android.content.Context
import android.os.Build
import android.view.WindowInsets
import android.view.WindowManager

/**
 * How far from the top and bottom of the screen Saarthi's windows stay, in pixels: clear of the
 * status bar and the navigation bar. Windows placed closer are moved by the system one by one, and
 * the Stop button would no longer line up with the panel it belongs to.
 */
internal data class ScreenEdges(val top: Int, val bottom: Int) {
    companion object {
        private const val MARGIN_DP = 2

        fun of(context: Context): ScreenEdges {
            val margin = (MARGIN_DP * context.resources.displayMetrics.density).toInt()
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                val types = WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout()
                val insets = context.getSystemService(WindowManager::class.java).maximumWindowMetrics
                    .windowInsets.getInsetsIgnoringVisibility(types)
                return ScreenEdges(insets.top + margin, insets.bottom + margin)
            }
            return ScreenEdges(
                systemSize(context, "status_bar_height") + margin,
                systemSize(context, "navigation_bar_height") + margin,
            )
        }

        @SuppressLint("DiscouragedApi", "InternalInsetResource")
        private fun systemSize(context: Context, name: String): Int {
            val id = context.resources.getIdentifier(name, "dimen", "android")
            return if (id == 0) 0 else context.resources.getDimensionPixelSize(id)
        }
    }
}
