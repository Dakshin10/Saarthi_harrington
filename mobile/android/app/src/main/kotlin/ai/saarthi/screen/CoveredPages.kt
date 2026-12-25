package ai.saarthi.screen

import ai.saarthi.screen.ScreenNormalizer.RawNode

/**
 * An app may open a page on top of another one in the same window (Zomato's profile over its home).
 * Android still calls the items of the lower page visible, so they are told apart here.
 */
object CoveredPages {
    /** One child of a container: its [drawn] order, its place, and its items in the list of nodes. */
    data class Layer(val drawn: Int, val left: Double, val top: Double, val right: Double, val bottom: Double, val items: IntRange)

    /** A layer this large is a page. */
    private const val PAGE_WIDTH = 0.95
    private const val PAGE_HEIGHT = 0.85

    /** An empty layer with a few buttons (a bar at the bottom) hides nothing: a page is filled. */
    private const val FILLED = 0.5
    private const val SLICES = 50

    /** The items of [nodes] that lie under a page drawn later. */
    fun hidden(layers: List<Layer>, nodes: List<RawNode>): Set<Int> {
        if (layers.size < 2) return emptySet()
        val pages = layers.filter { isPage(it) && filled(it, nodes) >= FILLED }
        return layers.filter { low -> pages.any { it.drawn > low.drawn && covers(it, low) } }.flatMap { it.items }.toSet()
    }

    private fun isPage(l: Layer) = l.right - l.left >= PAGE_WIDTH && l.bottom - l.top >= PAGE_HEIGHT

    private fun covers(page: Layer, low: Layer) =
        page.left <= low.left && page.top <= low.top && page.right >= low.right && page.bottom >= low.bottom

    /** Share of the screen's height that has a named item of this layer on it. */
    private fun filled(l: Layer, nodes: List<RawNode>): Double {
        val named = l.items.map(nodes::get).filter {
            it.visible && it.boundsNorm.size == 4 && !(it.text.isNullOrBlank() && it.desc.isNullOrBlank())
        }
        val used = (0 until SLICES).count { i ->
            val y = (i + 0.5) / SLICES
            named.any { y in it.boundsNorm[1]..it.boundsNorm[3] }
        }
        return used / SLICES.toDouble()
    }
}
