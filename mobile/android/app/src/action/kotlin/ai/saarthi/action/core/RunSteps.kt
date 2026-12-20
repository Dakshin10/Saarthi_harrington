package ai.saarthi.action.core

/**
 * The checklist shown while Saarthi works, built from the progress sentences of the run. Immutable:
 * every change returns a new list.
 */
data class RunSteps(
    private val captions: List<String> = emptyList(),
    /** The run will stop to ask before it sends or saves: shown as a last, waiting row. */
    private val asksLater: Boolean = false,
    /** The user just said yes, and the next step has not been named yet. */
    private val justConfirmed: Boolean = false,
) {
    enum class Mark { DONE, CURRENT, PENDING }

    data class Row(val label: String, val mark: Mark)

    val current: String? get() = captions.lastOrNull()

    /** With one step a small pill says enough; from the second step on the list is worth showing. */
    val worthListing: Boolean get() = captions.size >= 2

    /** Adds a step. Going back to an earlier step drops the ones after it; a repeat changes nothing. */
    fun plus(caption: String): RunSteps {
        val label = tidy(caption)
        if (label.isEmpty()) return this
        val seen = captions.indexOf(label)
        val next = if (seen >= 0) captions.take(seen + 1) else captions + label
        return copy(captions = next, justConfirmed = false)
    }

    fun askingLater(): RunSteps = copy(asksLater = true)

    /** The user said yes: the waiting row becomes a finished one. */
    fun confirmed(label: String): RunSteps = plus(label).copy(asksLater = false, justConfirmed = true)

    /** The latest rows; [askLabel] names the row for the question that is still to come. */
    fun rows(askLabel: String): List<Row> {
        val steps = captions.mapIndexed { i, label ->
            Row(label, if (i == captions.lastIndex && !justConfirmed) Mark.CURRENT else Mark.DONE)
        }
        val all = if (asksLater) steps + Row(askLabel, Mark.PENDING) else steps
        return all.takeLast(MAX_ROWS)
    }

    companion object {
        const val MAX_ROWS = 4

        /** A step name, not a sentence: no full stop at the end. */
        private fun tidy(caption: String) = caption.trim().trimEnd('.', '…', '।', ' ')
    }
}
