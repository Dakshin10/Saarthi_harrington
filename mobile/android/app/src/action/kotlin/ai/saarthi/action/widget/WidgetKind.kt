package ai.saarthi.action.widget

import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.graphics.Bitmap
import android.util.Log
import java.io.ByteArrayOutputStream

/**
 * The widgets the app can offer in its settings, each with the size it is shown in there.
 * The same codes as HomeWidget in widget_gallery_screen.dart: change both together.
 */
enum class WidgetKind(val code: String, val provider: Class<out SaarthiWidget>, val widthDp: Int, val heightDp: Int) {
    TALK("talk", TalkWidget::class.java, 340, 84),
    MODE("mode", ModeWidget::class.java, 340, 84),
    SHORTCUTS("shortcuts", ShortcutsWidget::class.java, 340, 176),
    SMALL("small", SmallWidget::class.java, 168, 176),
    ;

    /** Asks the home screen to add this widget; it shows its own "Add" page. False when it cannot. */
    fun pin(context: Context): Boolean {
        val manager = AppWidgetManager.getInstance(context) ?: return false
        if (!manager.isRequestPinAppWidgetSupported) return false
        return runCatching { manager.requestPinAppWidget(ComponentName(context, provider), null, null) }
            .onFailure { Log.w(TAG, "could not ask for $code: ${it.javaClass.simpleName}") }
            .getOrDefault(false)
    }

    private fun picture(context: Context): ByteArray? = runCatching {
        val bitmap = provider.getDeclaredConstructor().newInstance().picture(context, widthDp, heightDp)
        ByteArrayOutputStream().use {
            bitmap.compress(Bitmap.CompressFormat.PNG, 100, it)
            bitmap.recycle()
            it.toByteArray()
        }
    }.onFailure { Log.w(TAG, "could not draw $code: ${it.javaClass.simpleName}") }.getOrNull()

    companion object {
        private const val TAG = "WidgetKind"

        fun of(code: String?): WidgetKind? = entries.firstOrNull { it.code == code }

        /** A PNG of every widget as it looks now. One that cannot be drawn is left out. */
        fun pictures(context: Context): Map<String, ByteArray> =
            entries.mapNotNull { kind -> kind.picture(context)?.let { kind.code to it } }.toMap()
    }
}
