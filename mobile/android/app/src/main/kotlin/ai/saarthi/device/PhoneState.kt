package ai.saarthi.device

import android.content.Context
import android.hardware.camera2.CameraManager
import android.os.Handler
import android.provider.Settings
import ai.saarthi.resolve.PostSpec.Device

/** Reads the phone's own settings. It never changes them and needs no permission. */
object PhoneState {
    /** The setting's raw value, or null when it cannot be read. The torch has no setting: see [TorchWatch]. */
    fun read(context: Context, device: Device): Int? = runCatching {
        val resolver = context.contentResolver
        when (device) {
            Device.WIFI -> Settings.Global.getInt(resolver, Settings.Global.WIFI_ON)
            Device.BLUETOOTH -> Settings.Global.getInt(resolver, Settings.Global.BLUETOOTH_ON)
            Device.SCREEN_TIMEOUT -> Settings.System.getInt(resolver, Settings.System.SCREEN_OFF_TIMEOUT)
            Device.TORCH -> null
        }
    }.getOrNull()
}

/** Reports the torch as 1 or 0: once at the start, then on every change. */
class TorchWatch(context: Context, private val handler: Handler, private val onState: (Int) -> Unit) {
    private val cameras = context.getSystemService(CameraManager::class.java)
    private val lit = HashMap<String, Boolean>()
    private val callback = object : CameraManager.TorchCallback() {
        override fun onTorchModeChanged(cameraId: String, enabled: Boolean) {
            lit[cameraId] = enabled
            onState(if (lit.values.any { it }) 1 else 0)
        }
    }

    fun start() {
        runCatching { cameras?.registerTorchCallback(callback, handler) }
    }

    fun stop() {
        runCatching { cameras?.unregisterTorchCallback(callback) }
    }
}
