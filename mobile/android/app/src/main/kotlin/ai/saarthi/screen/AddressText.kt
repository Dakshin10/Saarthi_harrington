package ai.saarthi.screen

/**
 * Postal addresses on a screen: hidden before anything leaves the phone, and never chosen without
 * a yes. The server does the same (addresses.py); both read tests/fixtures/address_cases.json. An
 * address is known by how it is written (a house number, a street, a PIN code), never by the app.
 */
object AddressText {
    const val HIDDEN = "[address]"

    private val I = RegexOption.IGNORE_CASE
    private val PIN_CODE = Regex("""(?<![\d₹.,])[1-9]\d{2}\s?\d{3}(?![\d.])""")
    private val COUNTRY = Regex("""\bIndia\b""", I)
    private val STREET = Regex(
        """\w[\w.]*\s+(?:street|road|rd|nagar|colony|lane|layou?t?|apartments?|apts|marg|enclave|avenue|""" +
            """residency|salai|theru|gali|housing unit|industrial est\w*)\b""", I,
    )
    private val PART_OF_ONE = Regex("""\w[\w.]*\s+(?:post|cross|phase|block|sector|towers?|village|taluk|district|main)\b""", I)
    private val HOUSE_NUMBER = Regex("""#?\s*\d{1,4}[A-Za-z]?(?:\s?[/-]\s?\w{1,5})*""", I)
    private val HOUSE_NAMED = Regex("""(?:no|door|flat|plot|house|h|d)\b\.?\s*(?:no\b\.?)?\s*#?\w{0,2}\d\w*\b.*""", I)
    private val HOUSE_AND_STREET = Regex("""\d{1,4}[A-Za-z]?(?:[/-]\w{1,5})?\s+\D+""", I)
    private val LEAD = Regex("""\baddress description is\b\s*:?\s*\S|\baddress name is\b.*,""", I)
    private val HERE = Regex("""^(.*\b[Cc]urrent [Ll]ocation)\s+[^\p{L}\p{N}\s]*(?=[A-Z\d])(.+)$""")
    private val DELIVERING = Regex("""^\W*(?:delivering|deliver|delivery) to\s+""", I)
    private val SEPARATOR = Regex("""\s*,\s*|\s+-\s+|\n""")
    private const val MIN_WORD = 3
    private const val LONGEST_NAME = 2
    private val COMMON = (
        "the and for from with open show find book ride take please get app india road street mail " +
            "email read send you are this that new near order food deliver"
        ).split(" ").toSet()

    private fun parts(text: String) = SEPARATOR.split(text).map(String::trim).filter(String::isNotEmpty)

    private fun words(text: String): Set<String> =
        text.lowercase().split(Regex("[^\\p{L}\\p{M}\\p{N}_]+")).filter { it.length >= MIN_WORD && it !in COMMON }.toSet()

    fun looksLikeAddress(raw: String): Boolean {
        if (HIDDEN in raw || LEAD.containsMatchIn(raw)) return true
        val text = DELIVERING.replaceFirst(raw, "")
        if (text.count { it == ',' } >= 2 && (PIN_CODE.containsMatchIn(text) || COUNTRY.containsMatchIn(text))) return true
        val parts = parts(text)
        if (parts.size < 2) return false
        val streets = parts.indices.filter { STREET.containsMatchIn(parts[it]) }
        val weaker = parts.count { PART_OF_ONE.containsMatchIn(it) }
        if (streets.isEmpty() && weaker < 2) return false
        if (streets.size + weaker >= 2) return true
        val house = parts.indexOfFirst {
            HOUSE_NUMBER.matches(it) || HOUSE_NAMED.matches(it) || isHouseAndStreet(it)
        }
        return house >= 0 && house <= streets.first()
    }

    private fun isHouseAndStreet(part: String) = HOUSE_AND_STREET.matches(part) && STREET.containsMatchIn(part)

    /** One line of a picture's text. It may be only a part of an address, so less is enough. */
    fun isAddressLine(text: String): Boolean = looksLikeAddress(text) || HERE.matches(text) || isHouseAndStreet(text.trim())

    /** [text] without an address in it. The name the user gave the place ("Home") stays. */
    fun mask(text: String, goal: String = ""): String {
        HERE.matchEntire(text)?.let { return "${it.groupValues[1]} $HIDDEN" }
        if (text.trim() == HIDDEN || !looksLikeAddress(text)) return text
        val first = parts(text).firstOrNull().orEmpty()
        if (first.any(Char::isDigit) || LEAD.containsMatchIn(text) || DELIVERING.containsMatchIn(text)) return HIDDEN
        if (words(first).any { it in words(goal) }) return text // the place that the task is about
        if (first.split(Regex("\\s+")).size > LONGEST_NAME || STREET.containsMatchIn(first) || PART_OF_ONE.containsMatchIn(first)) return HIDDEN
        return if (first == HIDDEN) first else "$first, $HIDDEN"
    }

    /** Places that a page names as "Current location X": X is hidden where it stands alone, too. */
    fun placesNamed(texts: List<String>): Set<String> = texts.mapNotNull { HERE.matchEntire(it)?.groupValues?.get(2)?.trim() }.toSet()

    /** Is [text] one of [places], perhaps with a symbol of an icon font before it? */
    fun isOneOf(text: String, places: Set<String>): Boolean =
        places.isNotEmpty() && text.trimStart { it in '\uE000'..'\uF8FF' || it.isWhitespace() }.trimEnd() in places

    // --- Choosing one ---------------------------------------------------------------------------

    private val CHOOSER = Regex(
        """\b(?:select|choose|pick|saved|add|set|change|search|confirm)\b(?:\s+(?:a|an|the|your|my|new|""" +
            """saved|delivery|another|different)){0,3}\s+(?:address(?:es)?|location)\b""" +
            """|\buse (?:my |your |this )?current location\b""", I,
    )
    private val TRIP = Regex("""\b(?:drop|destination|pick[- ]?up|where (?:to|do you want))\b""", I)
    private val CHOOSES = Regex(
        """^\W*(?:deliver (?:here|to this)\b.*|(?:confirm|save|use)(?: this| my| the)?(?: delivery)? """ +
            """(?:address|location)(?: details)?|set as (?:default|delivery)\b.*""" +
            """|(?:use|enable|allow|detect|turn on)(?: my| your)? (?:current|device) location\b.*""" +
            """|(?:search|enter|add)\b.{0,16}\b(?:location|address)\b.*)$""", I,
    )

    /** Does this page ask which address to use? A header that only shows one does not ask. */
    fun isChooser(texts: List<String>): Boolean = texts.any(CHOOSER::containsMatchIn) && !isTrip(texts)

    /** Where a ride goes is the task itself. */
    fun isTrip(texts: List<String>): Boolean = texts.any(TRIP::containsMatchIn)

    fun isChoosingLabel(label: String): Boolean = CHOOSES.matches(label)
}
