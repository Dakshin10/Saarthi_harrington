package ai.saarthi.action.core

/** How the last line of a run is shown. A question always comes with a way to answer it. */
sealed interface RunEnding {
    val line: String

    /** A plain sentence; nothing is expected from the user. */
    data class Say(override val line: String) : RunEnding

    /** Buttons for the answers the server offers. */
    data class Choose(override val line: String, val options: List<String>) : RunEnding

    /** "Shall I guide you instead?" with Yes and No. */
    data class OfferGuide(override val line: String) : RunEnding

    /** An open question: the user speaks the answer. */
    data class AskAloud(override val line: String) : RunEnding

    companion object {
        fun of(done: ActDone, guided: Boolean, canHear: Boolean, language: String): RunEnding {
            val line = done.captionText.ifBlank { done.speechText }
            val asks = line.trimEnd().endsWith("?")
            return when {
                done.chips.isNotEmpty() -> Choose(line, done.chips)
                !asks || done.outcome == "done" -> Say(line)
                done.outcome == "ask_user" && canHear -> AskAloud(line)
                done.outcome != "ask_user" && !guided -> OfferGuide(line)
                else -> Say(OverlayText.get(OverlayText.Key.ASK_AGAIN, language))
            }
        }
    }
}
