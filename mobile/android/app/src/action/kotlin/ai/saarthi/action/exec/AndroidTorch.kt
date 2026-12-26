package ai.saarthi.action.exec

import ai.saarthi.action.core.TorchControl
import android.content.Context
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.os.Handler

/**
 * Android's own torch control. It needs no permission and opens no camera.
 *
 * The answer is the state Android reports back, never the fact that the call went through.
 */
class AndroidTorch(context: Context, private val handler: Handler) : TorchControl {
    private val cameras = context.getSystemService(CameraManager::class.java)

    override fun set(on: Boolean, result: (Boolean) -> Unit) {
        val manager = cameras
        val id = manager?.let(::cameraWithTorch)
        if (manager == null || id == null) {
            result(false)
            return
        }
        var answered = false
        lateinit var watcher: CameraManager.TorchCallback
        fun answer(changed: Boolean) {
            if (answered) return
            answered = true
            manager.unregisterTorchCallback(watcher)
            result(changed)
        }
        watcher = object : CameraManager.TorchCallback() {
            override fun onTorchModeChanged(cameraId: String, enabled: Boolean) {
                if (cameraId == id && enabled == on) answer(true)
            }
        }
        manager.registerTorchCallback(watcher, handler)
        // In use by the camera app, or too hot: Android throws, and the torch stays as it was.
        if (runCatching { manager.setTorchMode(id, on) }.isFailure) {
            handler.post { answer(false) }
            return
        }
        handler.postDelayed({ answer(false) }, CONFIRM_MS)
    }

    private fun cameraWithTorch(manager: CameraManager): String? = runCatching {
        val withFlash = manager.cameraIdList.filter {
            manager.getCameraCharacteristics(it).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
        }
        withFlash.firstOrNull {
            manager.getCameraCharacteristics(it).get(CameraCharacteristics.LENS_FACING) == CameraCharacteristics.LENS_FACING_BACK
        } ?: withFlash.firstOrNull()
    }.getOrNull()

    private companion object {
        const val CONFIRM_MS = 2_000L
    }
}
