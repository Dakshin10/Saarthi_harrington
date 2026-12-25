package ai.saarthi.action.core

import ai.saarthi.voice.ControlGrammar

enum class OpeningAnswer { STUCK, YES, NO, STOP }

/**
 * Spoken answers while an app is to be opened. [ControlGrammar] knows most of the words; here the
 * app's name may be among them, and a yes must be nothing but a yes.
 * Kannada, Telugu and Malayalam words: NEEDS NATIVE REVIEW.
 */
object AppOpeningWords {
    private const val MAX_WORDS = 6

    /** Anywhere in a short sentence. These hold negations, so they are looked for first. */
    private val STUCK = listOf(
        "can't find", "cant find", "cannot find", "can not find", "couldn't find", "don't see", "do not see", "can't see",
        "not there", "don't know", "dont know", "do not know", "no idea", "where",
        "கிடைக்கல", "கிடைக்கவில்லை", "காணோம்", "காணல", "தெரியல", "தெரியவில்லை", "தெரியாது", "எங்க",
        "kidaikkala", "kidaikala", "kidaikkavillai", "kaanom", "theriyala", "theriyavillai", "theriyathu",
        "नहीं मिल", "नही मिल", "नहीं दिख", "दिख नहीं", "नहीं पता", "पता नहीं", "नहीं मालूम", "कहाँ", "कहां",
        "nahi mil", "nahin mil", "dikh nahi", "nahi pata", "pata nahi", "kahan", "kaha hai",
        "ಸಿಗುತ್ತಿಲ್ಲ", "ಸಿಗ್ತಿಲ್ಲ", "ಸಿಗಲಿಲ್ಲ", "ಕಾಣುತ್ತಿಲ್ಲ", "ಕಾಣಿಸುತ್ತಿಲ್ಲ", "ಗೊತ್ತಿಲ್ಲ", "ಎಲ್ಲಿ", "sigtilla", "gottilla", "ellide",
        "కనిపించడం లేదు", "కనిపించట్లేదు", "కనపడ", "దొరకడం లేదు", "దొరకట్లేదు", "తెలియదు", "తెలీదు", "ఎక్కడ",
        "kanipinchatledu", "dorakatledu", "teliyadu", "ekkada",
        "കാണുന്നില്ല", "കാണാനില്ല", "കിട്ടുന്നില്ല", "അറിയില്ല", "എവിടെ", "kaanunnilla", "kittunnilla", "ariyilla", "evide",
    )

    private val NO = setOf(
        "no", "nope", "not", "don't", "dont", "never",
        "இல்லை", "இல்ல", "வேண்டாம்", "வேணாம்", "illa", "illai", "vendaam", "vendam", "venaam", "venam",
        "नहीं", "नही", "मत", "nahi", "nahin", "mat", "ಇಲ್ಲ", "ಬೇಡ", "beda",
        "లేదు", "వద్దు", "ledu", "vaddu", "ഇല്ല", "വേണ്ട", "venda",
    )
    private val SHOW = listOf("show me", "காட்டு", "kaattu", "दिखाओ", "dikhao", "ತೋರಿಸ", "torisi", "చూపించ", "chupinchu", "കാണിക്ക", "kaanikku")

    private val YES = setOf(
        "yes", "yeah", "yep", "ok", "okay", "sure", "open",
        "ஆம்", "ஆமா", "ஆமாம்", "சரி", "திற", "திறங்க", "aam", "aama", "aamaam", "seri", "thira",
        "हाँ", "हां", "जी", "ठीक", "खोलो", "खोलिए", "खोल", "haan", "ha", "ji", "kholo", "ಹೌದು", "ಸರಿ", "ತೆರೆಯಿರಿ", "ತೆರೆ", "haudu", "sari",
        "అవును", "సరే", "తెరువు", "తెరవండి", "avunu", "sare", "അതെ", "ശരി", "തുറക്കൂ", "athe", "shari",
    )
    private val FILLERS = setOf("please", "it", "the", "app", "for", "me", "now", "do", "you", "can", "है", "दो", "hai", "do")

    fun of(text: String, appName: String): OpeningAnswer? {
        val plain = text.lowercase().replace('’', '\'').replace(Regex("[.,!?।\"]+"), " ").trim().replace(Regex("\\s+"), " ")
        if (plain.isEmpty()) return null
        val nameless = plain.replace(appName.lowercase(), " ").trim().replace(Regex("\\s+"), " ")
        val words = nameless.split(" ").filter { it.isNotEmpty() }
        if (words.isEmpty() || words.size > MAX_WORDS) return null
        if (STUCK.any { it in nameless }) return OpeningAnswer.STUCK
        val command = ControlGrammar.match(nameless)
        return when {
            command == ControlGrammar.Command.STOP -> OpeningAnswer.STOP
            command == ControlGrammar.Command.CANT_FIND || command == ControlGrammar.Command.WHERE -> OpeningAnswer.STUCK
            words.any { it in NO } || SHOW.any { it in nameless } || command == ControlGrammar.Command.NO -> OpeningAnswer.NO
            isYes(words) || command == ControlGrammar.Command.YES -> OpeningAnswer.YES
            else -> null
        }
    }

    /** One word may be unknown next to two that agree: the app's name in the user's own script. */
    private fun isYes(words: List<String>): Boolean {
        val agreeing = words.count { it in YES }
        val unknown = words.count { it !in YES && it !in FILLERS }
        return agreeing > 0 && unknown <= (if (agreeing > 1) 1 else 0)
    }
}
