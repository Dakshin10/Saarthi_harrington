package ai.saarthi.action.core

/**
 * Changing the message on the confirm card: the same request is made again with the new words. Only
 * offered when the old words appear exactly once in the request, so nothing else can change.
 */
object MessageEdit {
    const val MAX_CHARS = 250
    private const val QUOTES = "“”\""

    fun possible(goal: String, message: String?): Boolean = find(goal, message) != null

    /** The request with the new message, in quotes so that any words can be used; null if it cannot be done. */
    fun replace(goal: String, message: String, edited: String): String? {
        val at = find(goal, message) ?: return null
        val text = edited.filter { it !in QUOTES }.split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ")
        if (text.isEmpty()) return null
        val quoted = at.first > 0 && goal[at.first - 1] in QUOTES && goal.getOrNull(at.last + 1)?.let { it in QUOTES } == true
        val range = if (quoted) at.first - 1..at.last + 1 else at
        return goal.replaceRange(range, "“${text.take(MAX_CHARS)}”")
    }

    private fun find(goal: String, message: String?): IntRange? {
        if (message.isNullOrBlank()) return null
        val words = Regex("(?<![\\p{L}\\p{M}\\p{N}])" + Regex.escape(message.trim()) + "(?![\\p{L}\\p{M}\\p{N}])")
        return words.findAll(goal).singleOrNull()?.range
    }
}
