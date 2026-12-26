package ai.saarthi.action.exec

import ai.saarthi.action.core.Scroller
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction

/** Reads which controls of a page can scroll, and which way. */
object ScrollReader {
    private const val MAX_NODES = 600
    private val UP = setOf(AccessibilityAction.ACTION_SCROLL_BACKWARD.id, AccessibilityAction.ACTION_SCROLL_UP.id)
    private val DOWN = setOf(AccessibilityAction.ACTION_SCROLL_FORWARD.id, AccessibilityAction.ACTION_SCROLL_DOWN.id)

    fun read(root: AccessibilityNodeInfo): List<Scroller> {
        val found = mutableListOf<Scroller>()
        val open = ArrayDeque(listOf(root))
        var left = MAX_NODES
        while (open.isNotEmpty() && left-- > 0) {
            val node = open.removeFirst()
            if (node.isVisibleToUser && node.isScrollable) {
                val ways = node.actionList.map { it.id }.toSet()
                found += Scroller(node.className?.toString(), up = ways.any(UP::contains), down = ways.any(DOWN::contains))
            }
            for (i in 0 until node.childCount) node.getChild(i)?.let(open::addLast)
        }
        return found
    }
}
