package ai.saarthi.action.core

/**
 * Finds the one installed app that a request names ("Book a taxi on Rapido"). It runs on the phone:
 * only the match is sent, never the list. A name counts after a word that opens an app or points
 * into one, or with an ending of an Indian language; "phone" or "photos" elsewhere describe the task.
 */
object AppNames {
    private const val OPENS = """(?:open|launch|start|go to|use|check|திற|खोलो)"""
    private const val INTO = """(?:on|in|using|from|with|via|through|inside)"""
    private const val WITHIN = """(?:the |my |a )?"""

    /** "Swiggy-la", "Rapido mein", "Swiggy திற". */
    private const val AFTER =
        """(?:\s?-?(?:la|le|il|lo|mein|me|par|pe|ni|nu|ku|app|thira|thirandhu|kholo|kholkar|open)(?!\w)|\s?-?[\u0900-\u0D7F])"""

    /** Too general to be an app unless the user opens it. */
    private val GENERAL = setOf("phone", "google", "home", "assistant", "music", "video", "videos", "store", "tips", "notes", "messages", "contacts")
    private const val MIN_NAME = 2

    fun find(request: String, apps: List<FoundApp>): FoundApp? {
        val said = plain(request)
        val allowed = apps.filterNot { LocalActionSafety.isDeniedPackage(it.packageName) }
        val named = allowed.mapNotNull { app ->
            // "Rapido: Bike-Taxi & Auto" is called Rapido.
            val names = listOf(app.name, app.name.split(Regex("[:|–—]| - ")).first()).map(::plain).filter { it.length >= MIN_NAME }.distinct()
            names.mapNotNull { name -> place(said, name)?.let { Found(app, name, it.first, it.second) } }.maxByOrNull { it.name.length }
        }
        // "YouTube Music" is one name, not YouTube.
        val whole = named.filter { a -> named.none { b -> b !== a && b.at <= a.at && b.at + b.name.length > a.at + a.name.length } }
        val best = whole.filter { it.opened }.minByOrNull { it.at } ?: whole.maxByOrNull { it.at } ?: return null
        // Two apps with one name: the server and the user decide.
        if (whole.any { it !== best && it.name == best.name }) return null
        return FoundApp(best.app.packageName, best.app.name.split(Regex("[:|–—]| - ")).first().trim())
    }

    private class Found(val app: FoundApp, val name: String, val at: Int, val opened: Boolean)

    /** Where [name] is in [said], and whether the user asks to open it. */
    private fun place(said: String, name: String): Pair<Int, Boolean>? {
        val word = Regex.escape(name)
        Regex("""(?<!\w)$OPENS $WITHIN($word)(?!\w)""").find(said)?.let { return it.groups[1]!!.range.first to true }
        if (name in GENERAL) return null
        Regex("""(?<!\w)$INTO $WITHIN($word)(?!\w)""").findAll(said).lastOrNull()?.let { return it.groups[1]!!.range.first to false }
        return Regex("""(?<!\w)($word)$AFTER""").find(said)?.let { it.groups[1]!!.range.first to false }
    }

    private fun plain(text: String) = text.lowercase().replace(Regex("[,.!?\"'’]+"), " ").replace(Regex("\\s+"), " ").trim()
}
