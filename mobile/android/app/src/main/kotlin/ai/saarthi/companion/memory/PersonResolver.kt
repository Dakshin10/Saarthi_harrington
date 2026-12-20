package ai.saarthi.companion.memory

/** What "call my son" resolved to. Null from [PersonResolver.resolve] means "not mine, pass it on". */
sealed class Resolution {
    abstract val whatsapp: Boolean

    data class Resolved(val person: Person, val phone: String, override val whatsapp: Boolean) : Resolution()
    data class NoNumber(val person: Person, override val whatsapp: Boolean) : Resolution()
    data class Ambiguous(val first: Person, val second: Person, override val whatsapp: Boolean) : Resolution()
}

/**
 * Matches a call request ("call my son", "magan-ukku call pannu", "बेटे को फोन करो") against
 * remembered people. Runs on the phone only. Never places a call: the caller opens the dialer.
 */
object PersonResolver {
    private val CALL_WORDS = listOf(
        "call", "phone", "ring", "dial", "kupidu", "koopidu", "lagao",
        "கூப்பிடு", "கால்", "போன்", "फोन", "फ़ोन", "कॉल", "लगाओ",
        "kare", "ಕರೆ", "ಫೋನ್", "ಕಾಲ್", "కాల్", "ఫోన్", "vili", "വിളിക്കൂ", "വിളിക്കുക", "വിളിക്ക്", "ഫോൺ", "കോൾ",
    ).map(MemoryNormalizer::normalize).distinct()

    private val WHATSAPP = Regex("""whats\s?app|watsapp|வாட்ஸ்\s?அப்|வாட்ஸ்அப்|व्हाट्सएप|वॉट्सऐप|ವಾಟ್ಸ್?\s?ಆ?ಪ್|ವಾಟ್ಸಾಪ್|వాట్సాప్|వాట్సప్|വാട്സ്\s?ആപ്പ്|വാട്സ്ആപ്പ്|വാട്സാപ്പ്""")

    /** A video call is a WhatsApp call: the phone's own dialer only makes voice calls. */
    private val VIDEO = Regex("""\bvideo\b""")

    /**
     * Case endings that may follow a name or relation word: -ukku, -kku, -ko, -ai, -kitta, -ji;
     * Kannada -ige/-nige/-ge/-kke, Telugu -ki/-ku, Malayalam -e/-ine/-nu/-ye/-ode.
     */
    private val SUFFIXES = listOf(
        "uku", "ku", "ko", "ki", "ke", "ka", "ai", "kita", "ta", "ji", "e", "a", "u",
        "ige", "nige", "ge", "ine", "nu", "ne", "ye", "ode", "kke",
    )
        .map(MemoryNormalizer::normalize)
        .toSet()

    private const val MIN_PREFIX = 3

    fun isCallRequest(utterance: String): Boolean {
        val tokens = tokens(utterance)
        return tokens.any { t -> CALL_WORDS.any { tokenMatches(t, it) } }
    }

    fun resolve(utterance: String, people: List<Person>): Resolution? {
        if (!isCallRequest(utterance)) return null
        val tokens = tokens(utterance)
        val lower = utterance.lowercase()
        val whatsapp = WHATSAPP.containsMatchIn(lower) || VIDEO.containsMatchIn(lower)
        val matched = people.filter { p -> p.aliases.any { matches(tokens, it.normalized) } }
            .ifEmpty { people.filter { p -> nameWords(p.name).any { word -> tokens.any { tokenMatches(it, word) } } } }
        return when {
            matched.isEmpty() -> null
            matched.size > 1 -> Resolution.Ambiguous(matched[0], matched[1], whatsapp)
            else -> {
                val person = matched.single()
                val phone = person.phone
                if (phone == null) Resolution.NoNumber(person, whatsapp)
                else Resolution.Resolved(person, phone, whatsapp)
            }
        }
    }

    /** "Nihil" is enough for the saved "Nihil Mukkesh". */
    private fun nameWords(name: String) = tokens(name).filter { it.length >= MIN_PREFIX }

    private fun tokens(utterance: String) =
        MemoryNormalizer.normalize(utterance).split(' ').filter { it.isNotEmpty() }

    private fun matches(tokens: List<String>, alias: String): Boolean {
        val parts = alias.split(' ').filter { it.isNotEmpty() }
        if (parts.isEmpty() || parts.size > tokens.size) return false
        return (0..tokens.size - parts.size).any { start ->
            parts.indices.all { i ->
                val token = tokens[start + i]
                // Only the last word may carry a case ending ("periya paiyan-ukku").
                if (i == parts.lastIndex) tokenMatches(token, parts[i]) else token == parts[i]
            }
        }
    }

    private fun tokenMatches(token: String, word: String): Boolean {
        if (token == word) return true
        if (word.length < MIN_PREFIX || !token.startsWith(word)) return false
        return token.removePrefix(word) in SUFFIXES
    }
}
