package ai.saarthi.action.widget

import ai.saarthi.R
import android.content.Context
import android.view.View
import android.widget.RemoteViews

/** B: the flower, "Saarthi", "Tap to talk" and the microphone. The whole card is one button. */
class TalkWidget : SaarthiWidget() {
    override val compactBelowDp = 64

    override fun draw(context: Context, words: Context, compact: Boolean): RemoteViews =
        RemoteViews(context.packageName, R.layout.widget_talk).apply {
            setImageViewBitmap(R.id.widget_flower, WidgetFlower.bitmap)
            setTextViewText(R.id.widget_name, words.getString(R.string.widget_name))
            setTextViewText(R.id.widget_line, words.getString(R.string.widget_talk))
            setViewVisibility(R.id.widget_line, if (compact) View.GONE else View.VISIBLE)
            val label = words.getString(R.string.widget_talk_label)
            onTap(context, android.R.id.background, WidgetButtons.talk, label)
            onTap(context, R.id.widget_mic, WidgetButtons.talk, label)
        }
}
