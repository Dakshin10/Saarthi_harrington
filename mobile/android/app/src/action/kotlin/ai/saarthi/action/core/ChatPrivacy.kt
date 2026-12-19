package ai.saarthi.action.core

/**
 * Hides other people's names on a messaging app's contact list before the screen leaves the phone.
 *
 * Only two labels on those rows are kept: a name the user said in the request, and the user's own
 * chat (shown as "(You)", without the name in front of it). Everything else becomes "[contact]".
 */
object ChatPrivacy {
    const val SELF = "(You)"
    const val HIDDEN = "[contact]"
    private val PACKAGES = setOf("com.whatsapp", "com.whatsapp.w4b")

    /** View ids that hold a person or group: the list rows, the recipient line and a chat's title. */
    private val PERSON_VIEWS = listOf("contactpicker_row", "recipients", "conversation_contact")

    /** A row's own description can be out of date (WhatsApp reuses rows), so it is never kept. */
    private const val ROW_CONTAINER = "contactpicker_row_container"

    fun mask(label: String?, viewId: String?, packageName: String, goal: String): String? {
        if (label == null || packageName !in PACKAGES) return label
        val id = viewId.orEmpty().substringAfterLast('/').lowercase()
        if (PERSON_VIEWS.none { it in id }) return label
        if (id == ROW_CONTAINER) return HIDDEN
        val name = clean(label)
        if (name.endsWith(SELF, ignoreCase = true)) return SELF
        return if (name.isNotEmpty() && saidInGoal(name, goal)) name else HIDDEN
    }

    private fun saidInGoal(name: String, goal: String): Boolean =
        Regex("(?<![\\p{L}\\p{N}])" + Regex.escape(name) + "(?![\\p{L}\\p{N}])", RegexOption.IGNORE_CASE)
            .containsMatchIn(clean(goal))

    /** Without the invisible direction marks WhatsApp puts around names. */
    private fun clean(text: String): String =
        text.filter { Character.getType(it) != Character.FORMAT.toInt() }.trim().replace(Regex("\\s+"), " ")
}
