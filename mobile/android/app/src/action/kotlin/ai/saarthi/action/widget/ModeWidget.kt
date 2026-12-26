package ai.saarthi.action.widget

import ai.saarthi.R
import ai.saarthi.action.AssistModeStore
import android.content.Context
import android.view.View
import android.widget.RemoteViews

/** C: the Guide and Action switch, and a microphone that starts in the chosen mode. */
class ModeWidget : SaarthiWidget() {
    /** Below this there is no room for "Saarthi" above a switch of 48 dp. */
    override val compactBelowDp = 82

    override fun draw(context: Context, words: Context, compact: Boolean): RemoteViews {
        val action = AssistModeStore.isAction(context)
        val name = words.getString(R.string.widget_name)
        return RemoteViews(context.packageName, R.layout.widget_mode).apply {
            setImageViewBitmap(R.id.widget_flower, WidgetFlower.bitmap)
            setTextViewText(R.id.widget_name, name)
            setViewVisibility(R.id.widget_name, if (compact) View.GONE else View.VISIBLE)
            half(words, Half(R.id.widget_guide, R.id.widget_guide_icon, R.id.widget_guide_text, R.string.widget_guide), !action)
            half(words, Half(R.id.widget_action, R.id.widget_action_icon, R.id.widget_action_text, R.string.widget_action), action)
            val talk = words.getString(R.string.widget_talk_label)
            val mic = if (action) WidgetButtons.modeTalkAction else WidgetButtons.modeTalkGuide
            onTap(context, android.R.id.background, mic, talk)
            onTap(context, R.id.widget_mic, mic, talk)
            setOnClickPendingIntent(R.id.widget_guide, WidgetButtons.chooseGuide.pendingIntent(context))
            val chooseAction = WidgetButtons.chooseAction(AssistModeStore.mayUseAction(context))
            setOnClickPendingIntent(R.id.widget_action, chooseAction.pendingIntent(context))
        }
    }

    private class Half(val box: Int, val icon: Int, val text: Int, val label: Int)

    private fun RemoteViews.half(words: Context, half: Half, chosen: Boolean) {
        val label = words.getString(half.label)
        setTextViewText(half.text, label)
        setTextColor(half.text, if (chosen) WHITE else DARK)
        setInt(half.icon, "setColorFilter", if (chosen) WHITE else BROWN)
        setInt(half.box, "setBackgroundResource", if (chosen) R.drawable.widget_switch_chosen else 0)
        setContentDescription(half.box, if (chosen) words.getString(R.string.widget_chosen, label) else label)
    }

    private companion object {
        const val WHITE = 0xFFFFFFFF.toInt()
        const val DARK = 0xFF4A1B10.toInt()
        const val BROWN = 0xFF8A5A3C.toInt()
    }
}
