package ai.saarthi.resolve

import ai.saarthi.net.model.WindowKind
import ai.saarthi.screen.ScreenSnapshot
import ai.saarthi.screen.SnapNode

/**
 * Finds a control of the app (or the system) that lies over the target, such as a floating search
 * bar, a round button or a fixed bar at the bottom. A tap on the target would press that control,
 * so the user is asked to scroll until the target is clear.
 */
object CoveringControl {
    enum class Scroll { DOWN, UP }

    /** Share of the target that may be hidden while its middle is free: a tap still lands on it. */
    private const val MAX_COVERED_FRACTION = 0.1f

    /** Which way to scroll to uncover the target. Null when it is clear, or when scrolling cannot help. */
    fun scrollToClear(targetId: String, targetNorm: List<Float>, snap: ScreenSnapshot): Scroll? {
        val order = snap.nodes.withIndex().associate { (i, n) -> n.id to i }
        val targetOrder = order[targetId] ?: return null
        val scrolling = ancestors(snap.node(targetId), snap).filter { it.scrollable }
        val list = scrolling.firstOrNull() ?: return null
        val cover = snap.nodes.withIndex().firstOrNull { (i, n) ->
            isControl(n) && covers(n.boundsNorm, targetNorm) &&
                (n.windowKind == WindowKind.SYSTEM || i > targetOrder) &&
                ancestors(n, snap).none { it.id == list.id }
        }?.value ?: return null
        val coverIsBelow = middle(cover.boundsNorm) >= middle(list.boundsNorm)
        return when {
            coverIsBelow && scrolling.any { it.canScrollForward } -> Scroll.DOWN
            !coverIsBelow && scrolling.any { it.canScrollBackward } -> Scroll.UP
            else -> null
        }
    }

    /** Large containers are layers, not controls. */
    private fun isControl(n: SnapNode): Boolean =
        n.visible && (n.clickable || n.checked != null) && !n.scrollable &&
            area(n.boundsNorm) < GuidanceConfig.MAX_CLICKABLE_ANCESTOR_AREA_RATIO

    private fun covers(cover: List<Float>, target: List<Float>): Boolean {
        if (cover.size != 4 || target.size != 4 || area(target) <= 0f) return false
        val x = (target[0] + target[2]) / 2
        val y = middle(target)
        val overMiddle = x >= cover[0] && x <= cover[2] && y >= cover[1] && y <= cover[3]
        val shared = listOf(maxOf(cover[0], target[0]), maxOf(cover[1], target[1]), minOf(cover[2], target[2]), minOf(cover[3], target[3]))
        return overMiddle || area(shared) / area(target) > MAX_COVERED_FRACTION
    }

    private fun ancestors(node: SnapNode?, snap: ScreenSnapshot): List<SnapNode> =
        generateSequence(node?.parentId?.let(snap::node)) { it.parentId?.let(snap::node) }.toList()

    private fun area(b: List<Float>): Float =
        if (b.size != 4) 0f else (b[2] - b[0]).coerceAtLeast(0f) * (b[3] - b[1]).coerceAtLeast(0f)

    private fun middle(b: List<Float>): Float = (b[1] + b[3]) / 2
}
