package ai.saarthi.screen

/** Tells a list that scrolls up and down from pages that turn sideways. */
object ScrollingList {
    /** Pages that turn sideways report "forward" and "backward" like lists do. */
    private val SIDEWAYS = listOf("pager", "horizontal")

    fun isSideways(className: String?): Boolean = SIDEWAYS.any { it in className.orEmpty().lowercase() }

    fun isList(className: String?, scrollable: Boolean): Boolean = scrollable && !isSideways(className)
}
