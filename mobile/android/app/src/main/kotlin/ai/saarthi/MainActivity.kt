package ai.saarthi

import ai.saarthi.bridge.SaarthiHostApiImpl
import ai.saarthi.session.SessionCoordinator
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine

class MainActivity : FlutterActivity() {
    private val coordinator = SessionCoordinator()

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
