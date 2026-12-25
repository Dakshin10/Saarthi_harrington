package ai.saarthi.action.core

/** One control that can be scrolled, and the ways it can still go. */
data class Scroller(val className: String?, val up: Boolean, val down: Boolean)

/** Whether a page can scroll further, so that nobody is asked for a scroll that does nothing. */
object ScrollRoom {
    /** Pages that turn sideways report "forward" and "backward" like lists do. */
    private val SIDEWAYS = listOf("pager", "horizontal")

    /** With no list known (some apps report none), the answer is yes: it can only be tried. */
    fun has(scrollers: List<Scroller>, down: Boolean): Boolean {
        val lists = scrollers.filter { s -> SIDEWAYS.none { it in s.className.orEmpty().lowercase() } }
        return lists.isEmpty() || lists.any { if (down) it.down else it.up }
    }
}
