package ai.saarthi

import ai.saarthi.bridge.SaarthiHostApiImpl
import ai.saarthi.mode.ModeHooksProvider
import ai.saarthi.session.SessionCoordinator
import ai.saarthi.voice.PendingWidgetTap
import ai.saarthi.voice.WidgetTap
import android.content.Intent
import android.os.Bundle
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine

class MainActivity : FlutterActivity() {
    private val coordinator = SessionCoordinator()

    override fun onCreate(savedInstanceState: Bundle?) {
        keepWidgetTap(intent, restored = savedInstanceState != null)
        super.onCreate(savedInstanceState)
    }

    override fun onNewIntent(intent: Intent) {
        keepWidgetTap(intent, restored = false)
        super.onNewIntent(intent)
    }

    /** The main screen takes the tap once it is ready. Only the action build has widgets. */
    private fun keepWidgetTap(intent: Intent?, restored: Boolean) {
        if (intent == null || !ModeHooksProvider.instance.actionModeAvailable) return
        if (!WidgetTap.isNewTap(restored, intent.flags)) return
        // Extras come from other apps too: ones that cannot be read are no tap.
        val tap = runCatching {
            WidgetTap.parse(
                intent.action,
                intent.getStringExtra(WidgetTap.EXTRA_ACTION),
                intent.getStringExtra(WidgetTap.EXTRA_MODE),
            )
        }.getOrNull() ?: return
        PendingWidgetTap.set(tap)
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        SaarthiHostApiImpl(this, coordinator).register(flutterEngine)
        ai.saarthi.companion.CompanionBridge.register(flutterEngine, this)
    }

    /**
     * A keyboard that closed while another app was in front was not told to this page: it kept an
     * empty space there, over the text box and the mode buttons.
     */
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) window.decorView.requestApplyInsets()
    }
}
