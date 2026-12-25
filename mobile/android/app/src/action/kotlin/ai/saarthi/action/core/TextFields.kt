package ai.saarthi.action.core

/** Whether the keyboard's connection may be typed into, from Android's `InputType` number. */
object TextFields {
    private const val CLASS_MASK = 0xF
    private const val CLASS_TEXT = 0x1
    private const val VARIATION_MASK = 0xFF0

    /** Password, visible password and web password. */
    private val SECRET = setOf(0x80, 0x90, 0xE0)

    /** Plain text only: numbers may be a PIN, and an unknown kind is refused. */
    fun keyboardTakesText(inputType: Int?): Boolean =
        inputType != null && inputType and CLASS_MASK == CLASS_TEXT && inputType and VARIATION_MASK !in SECRET

    /** Whether [shown] holds what was typed. Apps may space or capitalise it, so only letters and digits count. */
    fun shows(shown: String?, typed: String): Boolean {
        if (shown == null) return false
        val words = plain(typed)
        return if (words.isEmpty()) shown.contains(typed) else plain(shown).contains(words)
    }

    /** Whether any place the app reports its text in holds [typed]. One that cannot be read does not count. */
    fun anyShows(typed: String, vararg places: () -> String?): Boolean =
        places.any { shows(runCatching(it).getOrNull(), typed) }

    private fun plain(text: String): String = text.lowercase().filter {
        it.isLetterOrDigit() || it.category == CharCategory.NON_SPACING_MARK || it.category == CharCategory.COMBINING_SPACING_MARK
    }
}
