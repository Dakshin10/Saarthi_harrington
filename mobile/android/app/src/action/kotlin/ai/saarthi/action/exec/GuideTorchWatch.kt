package ai.saarthi.action.exec

import ai.saarthi.accessibility.AndroidSnapshotSource
import ai.saarthi.action.core.TorchWatch
import android.accessibilityservice.AccessibilityService
import android.graphics.Rect
import android.hardware.camera2.CameraManager
import android.os.Handler
import android.view.accessibility.AccessibilityNodeInfo

/** Watches the torch and finds its button in the open quick panel. It never switches the torch. */
class GuideTorchWatch(private val service: AccessibilityService, private val handler: Handler) : TorchWatch {
    private val cameras = service.getSystemService(CameraManager::class.java)
    private val lit = mutableSetOf<String>()
    private var known = false
    private var watcher: CameraManager.TorchCallback? = null

    override fun begin() {
        end()
        watcher = object : CameraManager.TorchCallback() {
            override fun onTorchModeChanged(cameraId: String, enabled: Boolean) {
                known = true
                if (enabled) lit += cameraId else lit -= cameraId
            }
        }.also { cameras?.registerTorchCallback(it, handler) }
    }

    override fun isOn(): Boolean? = if (known) lit.isNotEmpty() else null

    override fun button(): List<Float>? {
        val (width, height) = AndroidSnapshotSource.readPhysicalScreenSize(service).let { (w, h) -> w.toFloat() to h.toFloat() }
        val left = intArrayOf(MAX_NODES)
        val box = service.windows
            .mapNotNull { w -> runCatching { w.root }.getOrNull() }
            .filter { it.packageName?.toString() == QUICK_PANEL }
            .firstNotNullOfOrNull { find(it, null, left) } ?: return null
        return listOf(box.left / width, box.top / height, box.right / width, box.bottom / height).map { it.coerceIn(0f, 1f) }
    }

    override fun end() {
        watcher?.let { w -> runCatching { cameras?.unregisterTorchCallback(w) } }
        watcher = null
        known = false
        lit.clear()
    }

    /** The place of the button named "Torch", or of the pressable tile around that name. */
    private fun find(node: AccessibilityNodeInfo, tile: AccessibilityNodeInfo?, left: IntArray): Rect? {
        if (left[0]-- <= 0 || !node.isVisibleToUser) return null
        val pressable = if (node.isClickable) node else tile
        if (listOf(node.text, node.contentDescription).any { TorchWatch.names(it?.toString()) }) {
            val box = Rect().also((pressable ?: node)::getBoundsInScreen)
            if (!box.isEmpty) return box
        }
        for (i in 0 until node.childCount) {
            node.getChild(i)?.let { child -> find(child, pressable, left)?.let { return it } }
        }
        return null
    }

    private companion object {
        const val QUICK_PANEL = "com.android.systemui"
        const val MAX_NODES = 800
    }
}
