package ai.saarthi.action.widget

import ai.saarthi.action.AssistModeStore
import ai.saarthi.voice.WidgetTap
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Guide or Action tapped on the widget: the switch moves on the home screen and no app opens. */
class WidgetSwitchReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val tap = WidgetTap.parse(intent.action, action = null, mode = intent.getStringExtra(WidgetTap.EXTRA_MODE)) ?: return
        AssistModeStore.set(context, tap.mode == WidgetTap.ACTION)
        SaarthiWidget.redrawAll(context)
    }
}
