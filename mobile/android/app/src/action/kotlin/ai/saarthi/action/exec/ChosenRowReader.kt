package ai.saarthi.action.exec

import android.accessibilityservice.AccessibilityService
import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo

/** Finds the rows whose own radio circle is on, read only. See [ai.saarthi.action.core.ChosenRows]. */
class ChosenRowReader(private val service: AccessibilityService) {
    /** Normalized bounds of the chosen rows of [packageName], or nothing when it is not in front. */
    fun read(packageName: String, screenWidth: Int, screenHeight: Int): List<List<Float>> {
        val root = runCatching { service.rootInActiveWindow }.getOrNull() ?: return emptyList()
        if (root.packageName?.toString() != packageName || screenWidth <= 0 || screenHeight <= 0) return emptyList()
        val rows = mutableListOf<Rect>()
        collect(root, null, intArrayOf(MAX_NODES), rows)
        return rows.map {
            listOf(
                (it.left / screenWidth.toFloat()).coerceIn(0f, 1f),
                (it.top / screenHeight.toFloat()).coerceIn(0f, 1f),
                (it.right / screenWidth.toFloat()).coerceIn(0f, 1f),
                (it.bottom / screenHeight.toFloat()).coerceIn(0f, 1f),
            )
        }
    }

    private fun collect(node: AccessibilityNodeInfo, row: Rect?, left: IntArray, out: MutableList<Rect>) {
        if (left[0]-- <= 0) return
        val ownRow = if (node.isClickable) Rect().also(node::getBoundsInScreen) else row
        val radio = node.className?.contains("RadioButton") == true
        if (radio && !node.isClickable && node.isChecked && node.isVisibleToUser && row != null) out.add(row)
        for (i in 0 until node.childCount) node.getChild(i)?.let { collect(it, ownRow, left, out) }
    }

    private companion object {
        const val MAX_NODES = 400
    }
}
