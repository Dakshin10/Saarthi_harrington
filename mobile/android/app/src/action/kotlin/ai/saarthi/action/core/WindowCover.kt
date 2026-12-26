package ai.saarthi.action.core

/** One window of the system, in 0..1 of the screen. [layer] grows towards the user. */
data class Pane(val layer: Int, val system: Boolean, val left: Float, val top: Float, val right: Float, val bottom: Float)

/**
 * Is a heads-up notification or a similar strip of the system over this point? A tap would land on
 * it and open another app. Bars along the edges and the full notification panel are not strips:
 * the first take no taps meant for the app, and the second is a screen of its own.
 */
object WindowCover {
    private const val MIN_WIDTH = 0.5f
    private const val MIN_HEIGHT = 0.06f
    private const val MAX_HEIGHT = 0.6f
    private const val STARTS_ABOVE = 0.35f

    fun covers(panes: List<Pane>, x: Float, y: Float): Boolean {
        val app = panes.filter { !it.system }.maxOfOrNull { it.layer } ?: return false
        return panes.any { p ->
            p.system && p.layer > app && x in p.left..p.right && y in p.top..p.bottom &&
                p.right - p.left >= MIN_WIDTH && p.bottom - p.top in MIN_HEIGHT..MAX_HEIGHT && p.top < STARTS_ABOVE
        }
    }
}
