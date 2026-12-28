package ai.saarthi.action.core

/**
 * Finds the one installed app that a request names ("Book a taxi on Rapido"). It runs on the phone:
 * only the match is sent, never the list. A name counts after a word that opens an app or points
 * into one, or with an ending of an Indian language; "phone" or "photos" elsewhere describe the task.
 * When no app is named that way, a name that is no everyday word counts anywhere ("change ChatGPT to
 * light mode"), but not in a request to write to or call somebody, who may be called the same.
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

    /** Names of apps that are also words of a task. */
    private val EVERYDAY = GENERAL + setOf(
        "photos", "gallery", "camera", "clock", "alarm", "calendar", "calculator", "files", "file manager", "settings", "security", "weather",
        "maps", "mail", "email", "messaging", "browser", "internet", "recorder", "sound recorder", "voice recorder", "screen recorder",
        "compass", "scanner", "themes", "theme", "wallpaper", "wallpapers", "cleaner", "downloads", "radio", "fm radio", "health", "games",
        "game", "keep", "meet", "drive", "docs", "sheets", "lens", "translate", "translator", "wallet", "news", "books", "tv", "remote",
        "mirror", "screen", "torch", "flashlight", "light", "battery", "threads", "signal", "feedback", "services", "one", "x",
    )
    private const val MIN_ANYWHERE = 4
    private val TO_SOMEBODY = Regex("""(?<!\w)(?:message|msg|text|tell|ask|call|dial|ring|send|write|reply|e-?mail|chat|contact)(?!\w)""")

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
        val best = whole.filter { it.opened }.minByOrNull { it.at } ?: whole.maxByOrNull { it.at } ?: return anywhere(said, allowed)
        // Two apps with one name: the server and the user decide.
        if (whole.any { it !== best && it.name == best.name }) return null
        return FoundApp(best.app.packageName, best.app.name.split(Regex("[:|–—]| - ")).first().trim())
    }

    /** The one app whose name stands in [said] and cannot be meant otherwise. */
    private fun anywhere(said: String, apps: List<FoundApp>): FoundApp? {
        if (TO_SOMEBODY.containsMatchIn(said)) return null
        val named = apps.mapNotNull { app ->
            val name = app.name.split(Regex("[:|–—]| - ")).first().trim()
            val word = plain(name)
            val counts = word.length >= MIN_ANYWHERE && word !in EVERYDAY && Regex("""(?<!\w)${Regex.escape(word)}(?!\w)""").containsMatchIn(said)
            if (counts) FoundApp(app.packageName, name) else null
        }
        // "YouTube Music" is one name, not YouTube.
        return named.filter { a -> named.none { b -> b !== a && plain(b.name) != plain(a.name) && plain(a.name) in plain(b.name) } }.singleOrNull()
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
