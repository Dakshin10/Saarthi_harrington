package ai.saarthi.action.core

/**
 * Which row of a choice list is chosen. Some settings pages (Samsung's Light / Dark) draw the radio
 * circle as a node with no label and no press of its own, which the screen capture leaves out, so
 * the row would look the same chosen or not.
 */
object ChosenRows {
    /** [elements] with every element that fills one of the [chosen] rows marked as checked. */
    fun mark(elements: List<ViewElement>, chosen: List<List<Float>>): List<ViewElement> {
        if (chosen.isEmpty()) return elements
        return elements.map { e ->
            if (chosen.any { SnapshotFreshness.samePlace(it, e.boundsNorm) }) e.copy(checked = true) else e
        }
    }
}
