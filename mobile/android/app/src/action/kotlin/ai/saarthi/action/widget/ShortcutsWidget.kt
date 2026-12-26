package ai.saarthi.action.widget

import ai.saarthi.R
import android.content.Context
import android.widget.RemoteViews

/** D: the microphone, and four shortcuts that ask one question each. */
class ShortcutsWidget : SaarthiWidget() {
    private class Tile(val box: Int, val text: Int, val label: Int, val button: WidgetButton)

    private val tiles = listOf(
        Tile(R.id.widget_open_app, R.id.widget_open_app_text, R.string.widget_open_app, WidgetButtons.openApp),
        Tile(R.id.widget_message, R.id.widget_message_text, R.string.widget_message, WidgetButtons.message),
        Tile(R.id.widget_call, R.id.widget_call_text, R.string.widget_call, WidgetButtons.call),
        Tile(R.id.widget_event, R.id.widget_event_text, R.string.widget_event, WidgetButtons.event),
    )

    override fun draw(context: Context, words: Context, compact: Boolean): RemoteViews =
        RemoteViews(context.packageName, R.layout.widget_shortcuts).apply {
            setImageViewBitmap(R.id.widget_flower, WidgetFlower.bitmap)
            setTextViewText(R.id.widget_name, words.getString(R.string.widget_name))
            val talk = words.getString(R.string.widget_talk_label)
            onTap(context, android.R.id.background, WidgetButtons.shortcutsTalk, talk)
            onTap(context, R.id.widget_mic, WidgetButtons.shortcutsTalk, talk)
            for (tile in tiles) {
                val label = words.getString(tile.label)
                setTextViewText(tile.text, label)
                onTap(context, tile.box, tile.button, label)
            }
        }
}
