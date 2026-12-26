package ai.saarthi.action.core

/** How far a slider moves for one "more" or "less", and whether it did. */
object SliderMove {
    /** A step the user can see, and small enough to say "more" again. */
    private const val STEP = 0.2f

    /** Closer to the end than this is the end. */
    private const val END = 0.01f
    private const val MARGIN = 0.05f

    /** The value to ask for, or null when there is no range or the slider is at its end already. */
    fun target(min: Float, max: Float, current: Float, up: Boolean): Float? {
        val range = max - min
        if (!(range > 0f) || current.isNaN()) return null
        val left = if (up) max - current else current - min
        if (left <= range * END) return null
        return (if (up) current + range * STEP else current - range * STEP).coerceIn(min, max)
    }

    /** Where the handle stands: the slider's own width, less a margin at each end. */
    fun handleX(left: Float, right: Float, min: Float, max: Float, value: Float): Float {
        val margin = (right - left) * MARGIN
        val part = if (max > min) (value - min) / (max - min) else 0f
        return (left + (right - left) * part).coerceIn(left + margin, right - margin)
    }

    /** The setting itself changed the asked way, not only the picture of the slider. */
    fun saved(before: Int?, after: Int?, up: Boolean): Boolean =
        before != null && after != null && moved(before.toFloat(), after.toFloat(), up)

    fun moved(before: Float, after: Float, up: Boolean): Boolean = if (up) after > before else after < before
}
