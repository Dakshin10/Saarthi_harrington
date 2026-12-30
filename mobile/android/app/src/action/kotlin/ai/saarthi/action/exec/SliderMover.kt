package ai.saarthi.action.exec

import ai.saarthi.action.core.SliderMove
import android.accessibilityservice.AccessibilityService
import android.graphics.PointF
import android.graphics.Rect
import android.os.Bundle
import android.provider.Settings
import android.util.Log
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction
import android.view.accessibility.AccessibilityWindowInfo

/**
 * Moves a slider with accessibility's own "set progress", and reads its value back.
 *
 * Samsung's brightness slider only previews such a move: it saves when a finger lets go. So the
 * handle is then pressed where it stands ([handle]), and brightness counts only once it is saved.
 */
class SliderMover(private val service: AccessibilityService) {
    private class Moving(val node: AccessibilityNodeInfo, val before: Float, val up: Boolean, val target: Float, val brightness: Int?)

    private var moving: Moving? = null

    /** Asks the only slider inside [row] to move. Null when it accepted, else a reason code. */
    fun move(row: Rect, up: Boolean, isBrightness: Boolean): String? {
        moving = null
        val found = sliders(row) ?: return "slider_no_screen"
        val node = found.singleOrNull() ?: return if (found.isEmpty()) "slider_not_found" else "slider_ambiguous"
        val range = node.rangeInfo ?: return "slider_no_range"
        val target = SliderMove.target(range.min, range.max, range.current, up) ?: return "slider_at_end"
        moving = Moving(node, range.current, up, target, if (isBrightness) brightness() else null)
        val args = Bundle().apply { putFloat(AccessibilityNodeInfo.ACTION_ARGUMENT_PROGRESS_VALUE, target) }
        val accepted = runCatching { node.performAction(AccessibilityAction.ACTION_SET_PROGRESS.id, args) }.getOrDefault(false) ||
            runCatching { node.performAction(stepAction(up)) }.getOrDefault(false)
        return if (accepted) null else "slider_refused"
    }

    /** Where the only slider inside [row] stands, 0 to 1. Moves nothing. */
    fun value(row: Rect): Float? {
        // Only read here: a slider that offers no "set progress" still says where it stands.
        val found = sliders(row, toRead = true)
        val node = found?.singleOrNull()
        if (node == null) {
            Log.i("SaarthiAction", "slider_unread window=${found != null} count=${found?.size ?: 0} near=${near(row)}")
            return null
        }
        runCatching { node.refresh() }
        val range = node.rangeInfo ?: return null
        val size = range.max - range.min
        return if (size > 0f) ((range.current - range.min) / size).coerceIn(0f, 1f) else null
    }

    private fun sliders(row: Rect, toRead: Boolean = false): List<AccessibilityNodeInfo>? {
        val pages = pages().ifEmpty { return null }
        return pages.asSequence()
            .map { page -> mutableListOf<AccessibilityNodeInfo>().also { collect(page, row, toRead, intArrayOf(MAX_NODES), it) } }
            .firstOrNull { it.isNotEmpty() }.orEmpty()
    }

    /**
     * The active window, then the other windows of the same app from the top. Just after a page has
     * opened, MIUI still calls the page before it the active one.
     */
    private fun pages(): List<AccessibilityNodeInfo> {
        val active = runCatching { service.rootInActiveWindow }.getOrNull()
        val apps = runCatching { service.windows }.getOrNull().orEmpty()
            .filter { it.type == AccessibilityWindowInfo.TYPE_APPLICATION }.sortedByDescending { it.layer }
            .mapNotNull { runCatching { it.root }.getOrNull() }
            .filter { it.packageName != service.packageName }
        val app = (active?.takeIf { it.packageName != service.packageName } ?: apps.firstOrNull())?.packageName ?: return emptyList()
        return (listOfNotNull(active) + apps).filter { it.packageName == app }.distinct()
    }

    /** For the log, without any words of the page: what kind of controls lie where the slider was seen. */
    private fun near(row: Rect): String {
        val out = mutableListOf<String>()
        val left = intArrayOf(MAX_NODES)
        fun visit(node: AccessibilityNodeInfo) {
            if (left[0]-- <= 0) return
            val box = Rect().also(node::getBoundsInScreen)
            if (node.childCount == 0 && row.contains(box.centerX(), box.centerY())) {
                out += "${node.className?.toString()?.substringAfterLast('.')}:range=${node.rangeInfo != null}:on=${node.isEnabled}:seen=${node.isVisibleToUser}"
            }
            for (i in 0 until node.childCount) node.getChild(i)?.let(::visit)
        }
        val pages = pages().onEach(::visit)
        return "${pages.size} $out"
    }

    /** The middle of the slider's handle, after [move]. */
    fun handle(): PointF? {
        val m = moving ?: return null
        val range = m.node.rangeInfo ?: return null
        val box = Rect().also(m.node::getBoundsInScreen)
        val x = SliderMove.handleX(box.left.toFloat(), box.right.toFloat(), range.min, range.max, m.target)
        return PointF(x, box.exactCenterY())
    }

    private fun brightness(): Int? =
        runCatching { Settings.System.getInt(service.contentResolver, Settings.System.SCREEN_BRIGHTNESS) }.getOrNull()

    /** Whether the slider's own value has changed the asked way since [move]. */
    fun moved(): Boolean {
        val m = moving ?: return false
        if (!runCatching { m.node.refresh() }.getOrDefault(false)) return false
        val now = m.node.rangeInfo?.current ?: return false
        return SliderMove.moved(m.before, now, m.up) && (m.brightness == null || SliderMove.saved(m.brightness, brightness(), m.up))
    }

    private fun stepAction(up: Boolean) =
        if (up) AccessibilityNodeInfo.ACTION_SCROLL_FORWARD else AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD

    private fun collect(node: AccessibilityNodeInfo, row: Rect, toRead: Boolean, left: IntArray, out: MutableList<AccessibilityNodeInfo>) {
        if (left[0]-- <= 0) return
        if (node.isVisibleToUser && node.isEnabled && node.rangeInfo != null && (isSlider(node) || toRead && isSeekBar(node))) {
            val box = Rect().also(node::getBoundsInScreen)
            if (row.contains(box.centerX(), box.centerY())) out += node
        }
        for (i in 0 until node.childCount) node.getChild(i)?.let { collect(it, row, toRead, left, out) }
    }

    /** A progress bar has a range too, but nothing can move it. */
    private fun isSlider(node: AccessibilityNodeInfo): Boolean =
        node.actionList.any { it.id == AccessibilityAction.ACTION_SET_PROGRESS.id }

    private fun isSeekBar(node: AccessibilityNodeInfo) = node.className?.contains("SeekBar") == true

    private companion object {
        const val MAX_NODES = 600
    }
}
