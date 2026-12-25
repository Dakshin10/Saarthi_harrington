package ai.saarthi.screen

/**
 * Which window the user is looking at. Samsung floats a small suggestion bubble over other apps: it
 * is the top window, but the page is the one under it.
 */
object FrontWindow {
    /** Smaller than this share of the screen, and not in use, is a bubble. */
    private const val BUBBLE_SHARE = 0.1f

    data class Win(val share: Float, val inUse: Boolean)

    /** Index of the front window among [windows], topmost first; -1 when there is none. */
    fun pick(windows: List<Win>): Int {
        val page = windows.indexOfFirst { it.inUse || it.share >= BUBBLE_SHARE }
        return if (page >= 0) page else windows.indices.firstOrNull() ?: -1
    }
}
