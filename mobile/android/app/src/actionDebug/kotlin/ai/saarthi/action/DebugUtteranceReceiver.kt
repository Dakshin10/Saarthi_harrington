package ai.saarthi.action

import ai.saarthi.mode.ModeHooksProvider
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Base64

/**
 * Debug builds only. Starts a run for a request that `adb shell input text` cannot type, such as
 * Hindi or Tamil. It reuses the connection of the last run, so no address or token is passed in, and
 * the consent check, deny list and confirm cards apply as usual.
 *
 * adb shell am broadcast -n ai.saarthi.action/ai.saarthi.action.DebugUtteranceReceiver \
 *     -a ai.saarthi.action.DEBUG_UTTERANCE --es goal64 <base64 of UTF-8 text> --es lang hi
 */
class DebugUtteranceReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val goal = runCatching { String(Base64.decode(intent.getStringExtra("goal64"), Base64.DEFAULT)) }.getOrNull()
        val language = intent.getStringExtra("lang")
        if (goal.isNullOrBlank() || language == null) return
        val started = ModeHooksProvider.instance.handleBridgeCall("actionAgain", mapOf("goal" to goal, "language" to language))
        resultCode = if (started == true) 1 else 0
    }
}
