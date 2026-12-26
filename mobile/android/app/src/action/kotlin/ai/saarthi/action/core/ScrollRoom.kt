package ai.saarthi.action.core

import ai.saarthi.screen.ScrollingList

/** One control that can be scrolled, and the ways it can still go. */
data class Scroller(val className: String?, val up: Boolean, val down: Boolean)

/** Whether a page can scroll further, so that nobody is asked for a scroll that does nothing. */
object ScrollRoom {
    /** True only when a list says itself that it goes further. */
    fun known(scrollers: List<Scroller>, down: Boolean): Boolean =
        scrollers.any { !ScrollingList.isSideways(it.className) && if (down) it.down else it.up }

    /** With no list known (some apps report none), the answer is yes: it can only be tried. */
    fun has(scrollers: List<Scroller>, down: Boolean): Boolean {
        val lists = scrollers.filterNot { ScrollingList.isSideways(it.className) }
        return lists.isEmpty() || lists.any { if (down) it.down else it.up }
    }
}
