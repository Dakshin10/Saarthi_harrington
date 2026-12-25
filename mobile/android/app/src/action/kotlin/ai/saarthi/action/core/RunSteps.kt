package ai.saarthi.action.core

/** The step that is shown while Saarthi works, from the progress sentences of the run. Immutable. */
data class RunSteps(val current: String? = null) {
    /** The next step; a blank line keeps the one that is shown. */
    fun plus(caption: String): RunSteps {
        val label = caption.trim().trimEnd('.', '…', '।', ' ')
        return if (label.isEmpty()) this else RunSteps(label)
    }
}
