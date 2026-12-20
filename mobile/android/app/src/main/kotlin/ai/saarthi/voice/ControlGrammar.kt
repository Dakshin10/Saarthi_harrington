package ai.saarthi.voice

/**
 * ControlGrammar — matches short spoken commands to control actions.
 *
 * Supported commands (English, Tamil, Hindi, Kannada, Telugu, Malayalam: script and romanized).
 * Kannada, Telugu and Malayalam words: NEEDS NATIVE REVIEW.
 * Commands:
 *   REPEAT, SHOW_AGAIN, SLOWER, LOUDER, STOP, BACK, YES, NO, DONE, HELP,
 *   WHERE ("where is it?": pulse the highlight), CANT_FIND ("I can't find it": next recovery
 *   rung), WRONG_SCREEN ("this is the wrong screen": back cue). None of them ever taps.
 *
 * Rules:
 * - Only matches utterances ≤ 4 words
 * - Requires fuzzy similarity ≥ 0.85
 * - "no, I meant Instagram" must NOT match NO
 *
 * Full implementation in P5.
 */
object ControlGrammar {

    enum class Command { REPEAT, SHOW_AGAIN, SLOWER, LOUDER, STOP, BACK, YES, NO, DONE, HELP, WHERE, CANT_FIND, WRONG_SCREEN }

    private val phrases: Map<Command, List<String>> = mapOf(
        // Checked first: these longer phrases contain words ("no", "not") that the short commands use.
        Command.CANT_FIND to listOf(
            "i can't find it", "i cant find it", "can't find it", "cant find it", "can't find", "cant find",
            "i cannot find it", "cannot find it", "not there", "it is not there", "it's not there", "i don't see it",
            "नहीं मिल रहा", "नहीं मिला", "nahi mil raha", "nahi mila", "दिख नहीं रहा", "dikh nahi raha",
            "கிடைக்கவில்லை", "கிடைக்கல", "kidaikkala", "kidaikkavillai", "காணோம்", "kaanom",
            "ಸಿಗುತ್ತಿಲ್ಲ", "ಸಿಗ್ತಿಲ್ಲ", "sigtilla", "sigutilla",
            "కనిపించడం లేదు", "దొరకడం లేదు", "kanipinchatledu", "dorakatledu",
            "കാണുന്നില്ല", "കിട്ടുന്നില്ല", "kaanunnilla", "kittunnilla",
        ),
        Command.WRONG_SCREEN to listOf(
            "wrong screen", "wrong page", "this is wrong", "different screen", "this is the wrong screen",
            "गलत स्क्रीन", "galat screen", "गलत पेज", "galat page",
            "தவறான திரை", "thappu screen", "தப்பான பக்கம்", "thappana pakkam",
            "ತಪ್ಪು ಪರದೆ", "tappu screen", "తప్పు స్క్రీన్", "tappu screen", "തെറ്റായ സ്ക്രീൻ", "thettaya screen",
        ),
        Command.WHERE to listOf(
            "where", "where is it", "where is that", "where is the button", "where do i tap", "where to tap",
            "कहाँ है", "कहां है", "kahan hai", "kaha hai", "kahan",
            "எங்கே", "எங்க", "எங்கே இருக்கு", "enga", "engey", "enga irukku",
            "ಎಲ್ಲಿ", "ಎಲ್ಲಿದೆ", "elli", "ellide", "ఎక్కడ", "ఎక్కడ ఉంది", "ekkada", "ekkada undi",
            "എവിടെ", "എവിടെയാണ്", "evide", "evideyaanu",
        ),
        Command.SHOW_AGAIN to listOf(
            "show me again",
            "show again",
            "highlight again",
            "show target",
            "replay",
            "फिर से दिखाओ",
            "दोबारा दिखाओ",
            "phir se dikhao",
            "மீண்டும் காட்டு",
            "meendum kaattu",
            "ಮತ್ತೆ ತೋರಿಸಿ",
            "matte torisi",
            "మళ్ళీ చూపించు",
            "malli chupinchu",
            "വീണ്ടും കാണിക്കൂ",
            "veendum kaanikku",
        ),
        Command.REPEAT to listOf("repeat", "மீண்டும்", "meendum", "again", "phir se", "dobara", "दोबारा", "फिर से",
            "ಮತ್ತೆ", "matte", "ಇನ್ನೊಮ್ಮೆ", "innomme",
            "మళ్ళీ", "malli", "ఇంకోసారి", "inkosari",
            "വീണ്ടും", "veendum", "ഒന്നുകൂടി", "onnukoodi",
        ),
        Command.SLOWER to listOf("slower", "மெதுவாக", "methuvaga", "slow down",
            "ನಿಧಾನವಾಗಿ", "nidhanavagi", "నెమ్మదిగా", "nemmadiga", "പതുക്കെ", "pathukke",
        ),
        Command.LOUDER to listOf("louder", "சத்தமாக", "satthamaga", "volume up",
            "ಜೋರಾಗಿ", "joragi", "గట్టిగా", "gattiga", "ഉറക്കെ", "urakke",
        ),
        Command.STOP to listOf("stop", "நிறுத்து", "niruttu", "cancel", "ruko", "band karo", "रोको", "बंद करो",
            "ನಿಲ್ಲಿಸಿ", "ನಿಲ್ಲಿಸು", "nillisi", "ఆపు", "ఆపండి", "aapu", "aapandi", "നിർത്തൂ", "നിർത്തുക", "nirthu",
        ),
        Command.BACK to listOf("back", "பின்னால்", "pinnaal", "go back",
            "ಹಿಂದೆ", "hinde", "వెనక్కి", "venakki", "പിന്നോട്ട്", "തിരികെ", "pinnottu", "thirike",
        ),
        Command.YES to listOf("yes", "ஆம்", "ஆமா", "aam", "aama", "haan", "ha", "हाँ", "हां", "seri", "சரி", "ok",
            "ಹೌದು", "haudu", "ಸರಿ", "sari", "అవును", "avunu", "సరే", "sare", "അതെ", "athe", "ശരി", "shari",
        ),
        Command.NO to listOf("no", "இல்லை", "illa", "illai", "nahin", "nahi", "na", "नहीं", "வேண்டாம்", "vendaam",
            "ಇಲ್ಲ", "ಬೇಡ", "beda", "లేదు", "ledu", "వద్దు", "vaddu", "ഇല്ല", "വേണ്ട", "venda",
        ),
        Command.DONE to listOf("done", "முடிந்தது", "mudintathu", "finish",
            "ಆಯಿತು", "ಮುಗಿಯಿತು", "aayitu", "mugiyitu", "అయిపోయింది", "పూర్తయింది", "ayipoyindi", "കഴിഞ്ഞു", "kazhinju",
        ),
        Command.HELP to listOf("help", "உதவி", "udhavi",
            "ಸಹಾಯ", "sahaya", "సహాయం", "sahayam", "സഹായം",
        ),
    )

    private val taskOrAppNouns = Regex(
        "(\\b(whatsapp|youtube|settings|wifi|wi-fi|bluetooth|font|caption|open|turn|switch|enable|disable|increase|decrease|make|change|dark|hotspot)\\b|திற|ஆன்|அணை|खोल|बंद|चालू|ತೆರೆ|ಆನ್|ಆಫ್|తెరువ|తెరవ|ఆన్|ఆఫ్|തുറക്ക|ഓൺ|ഓഫ്)",
        RegexOption.IGNORE_CASE,
    )

    /**
     * Match a transcript to a control command.
     * Returns null if no confident match, utterance > 4 words, or it contains task/app nouns.
     */
    fun match(transcript: String): Command? {
        val cleaned = transcript.trim().lowercase().replace(Regex("[.,!?।]+$"), "").trim()
        if (cleaned.isEmpty()) return null
        val words = cleaned.split("\\s+".toRegex())
        if (words.size > 4) return null
        if (taskOrAppNouns.containsMatchIn(cleaned)) return null

        for ((command, candidates) in phrases) {
            for (candidate in candidates) {
                val threshold = if (command in EXACT_COMMANDS) 1.0f else 0.85f
                if (tokenRatio(cleaned, candidate) >= threshold) {
                    return command
                }
            }
        }
        return null
    }

    /** One-word commands that must match exactly ("where" alone, never "where is WhatsApp"). */
    private val EXACT_COMMANDS = setOf(
        Command.YES, Command.NO, Command.REPEAT, Command.STOP, Command.BACK, Command.HELP, Command.WHERE,
    )

    /** Simple token-overlap ratio for fuzzy matching. */
    private fun tokenRatio(a: String, b: String): Float {
        if (a == b) return 1.0f
        if (a.isEmpty() || b.isEmpty()) return 0.0f
        val aSet = a.split(" ").toSet()
        val bSet = b.split(" ").toSet()
        val intersection = aSet.intersect(bSet).size
        return intersection.toFloat() / maxOf(aSet.size, bSet.size).toFloat()
    }
}
