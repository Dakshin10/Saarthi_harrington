package ai.saarthi.action.widget

import ai.saarthi.R
import android.content.Context
import android.widget.RemoteViews

/** A: the flower, "Saarthi" and a small round microphone. The whole card is one button. */
class SmallWidget : SaarthiWidget() {
    override fun draw(context: Context, words: Context, compact: Boolean): RemoteViews =
        RemoteViews(context.packageName, R.layout.widget_small).apply {
            setImageViewBitmap(R.id.widget_flower, WidgetFlower.bitmap)
            setTextViewText(R.id.widget_name, words.getString(R.string.widget_name))
            val label = words.getString(R.string.widget_talk_label)
            onTap(context, android.R.id.background, WidgetButtons.smallTalk, label)
            onTap(context, R.id.widget_mic, WidgetButtons.smallTalk, label)
        }
}
