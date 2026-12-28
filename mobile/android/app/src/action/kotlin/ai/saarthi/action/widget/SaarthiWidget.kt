package ai.saarthi.action.widget

import ai.saarthi.MainActivity
import ai.saarthi.overlay.FlowerArt
import ai.saarthi.voice.WidgetTap
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.SizeF
import android.view.View
import android.widget.FrameLayout
import android.widget.RemoteViews
import java.util.Locale

/** A Saarthi home screen widget: what it shows depends only on the app's language and mode. */
abstract class SaarthiWidget : AppWidgetProvider() {
    /** Below this height the [compact] look is used, so that no button gets smaller than 48 dp. */
    protected open val compactBelowDp: Int = 0

    protected abstract fun draw(context: Context, words: Context, compact: Boolean): RemoteViews

    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        for (id in ids) manager.updateAppWidget(id, views(context, manager.getAppWidgetOptions(id)))
    }

    override fun onAppWidgetOptionsChanged(context: Context, manager: AppWidgetManager, id: Int, options: Bundle) =
        manager.updateAppWidget(id, views(context, options))

    private fun views(context: Context, options: Bundle): RemoteViews {
        val words = WidgetWords.of(context)
        if (compactBelowDp == 0) return draw(context, words, compact = false)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            // The home screen picks the largest one that fits, also after the phone is turned.
            return RemoteViews(
                mapOf(
                    SizeF(MIN_WIDTH_DP, MIN_HEIGHT_DP) to draw(context, words, compact = true),
                    SizeF(MIN_WIDTH_DP, compactBelowDp.toFloat()) to draw(context, words, compact = false),
                ),
            )
        }
        val height = options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, compactBelowDp)
        return draw(context, words, compact = height in 1 until compactBelowDp)
    }

    /** This widget as a picture, drawn by the same code as on the home screen. Main thread only. */
    internal fun picture(context: Context, widthDp: Int, heightDp: Int): Bitmap {
        val density = context.resources.displayMetrics.density
        val width = (widthDp * density).toInt()
        val height = (heightDp * density).toInt()
        val view = draw(context, WidgetWords.of(context), compact = heightDp < compactBelowDp).apply(context, FrameLayout(context))
        view.measure(
            View.MeasureSpec.makeMeasureSpec(width, View.MeasureSpec.EXACTLY),
            View.MeasureSpec.makeMeasureSpec(height, View.MeasureSpec.EXACTLY),
        )
        view.layout(0, 0, width, height)
        return Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888).also { view.draw(Canvas(it)) }
    }

    companion object {
        private const val MIN_WIDTH_DP = 100f
        private const val MIN_HEIGHT_DP = 40f

        /** Draws every widget on the home screen again, after the language or the mode changed. */
        fun redrawAll(context: Context) {
            val app = context.applicationContext
            val manager = AppWidgetManager.getInstance(app) ?: return
            for (provider in WidgetKind.entries.map { it.provider }) {
                val ids = manager.getAppWidgetIds(ComponentName(app, provider))
                if (ids.isNotEmpty()) provider.getDeclaredConstructor().newInstance().onUpdate(app, manager, ids)
            }
        }
    }
}

/** The widget's words in the language chosen in the app, which can differ from the phone's. */
internal object WidgetWords {
    private const val FLUTTER_PREFS = "FlutterSharedPreferences"
    private const val LANGUAGE_KEY = "flutter.saarthi_language"
    private val languages = setOf("en", "ta", "hi", "kn", "te", "ml")

    fun of(context: Context): Context {
        val saved = context.getSharedPreferences(FLUTTER_PREFS, Context.MODE_PRIVATE).getString(LANGUAGE_KEY, null)
        val config = Configuration(context.resources.configuration)
        config.setLocale(Locale(saved?.takeIf { it in languages } ?: "en", "IN"))
        return context.createConfigurationContext(config)
    }
}

/** The flower as a picture, painted by the app's own drawing code. */
internal object WidgetFlower {
    private const val SIZE_PX = 256

    /** FlowerArt leaves this much room around the petals for their shadow. */
    private const val MARGIN = 1.2f

    val bitmap: Bitmap by lazy {
        Bitmap.createBitmap(SIZE_PX, SIZE_PX, Bitmap.Config.ARGB_8888).also {
            val canvas = Canvas(it)
            canvas.translate(SIZE_PX / 2f, SIZE_PX / 2f)
            FlowerArt.drawFlower(canvas, SIZE_PX / 2f / MARGIN, Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG))
        }
    }
}

/** Makes [viewId] send [button]'s tap, with [label] read out by TalkBack. */
internal fun RemoteViews.onTap(context: Context, viewId: Int, button: WidgetButton, label: CharSequence) {
    setOnClickPendingIntent(viewId, button.pendingIntent(context))
    setContentDescription(viewId, label)
}

internal fun WidgetButton.pendingIntent(context: Context): PendingIntent {
    val intent = Intent(context, if (opensApp) MainActivity::class.java else WidgetSwitchReceiver::class.java)
        .setAction(WidgetTap.INTENT_ACTION)
        .setData(Uri.parse(data))
        .putExtra(WidgetTap.EXTRA_ACTION, action)
        .putExtra(WidgetTap.EXTRA_MODE, mode)
    val flags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
    if (!opensApp) {
        intent.addFlags(Intent.FLAG_RECEIVER_FOREGROUND)
        return PendingIntent.getBroadcast(context, requestCode, intent, flags)
    }
    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
    return PendingIntent.getActivity(context, requestCode, intent, flags)
}
