package ai.saarthi.overlay

/**
 * Phase 1b B2: the words on the celebration screen. ALREADY_DONE is shown when the goal was
 * already true when guidance started; DONE when the user finished it during the guide. Three
 * variants each, rotated per use. Tamil and Hindi lines: NEEDS NATIVE REVIEW.
 *
 * Every line is also spoken through the existing TTS, so lines carry no emoji, and the whole
 * list is given to the startup warm-up cache ([allSpokenLines]).
 */
object CelebrationText {
    enum class Kind { ALREADY_DONE, DONE }

    private val en = mapOf(
        Kind.ALREADY_DONE to listOf(
            "It's already done. Nothing to change!",
            "Good news: this is already on.",
            "You're all set already!",
        ),
        Kind.DONE to listOf(
            "You did it! Well done!",
            "Done! You did that yourself.",
            "Great job. That worked!",
        ),
    )

    // NEEDS NATIVE REVIEW
    private val ta = mapOf(
        Kind.ALREADY_DONE to listOf(
            "இது ஏற்கனவே முடிந்துவிட்டது. எதையும் மாற்ற வேண்டாம்!",
            "நல்ல செய்தி: இது ஏற்கனவே இயக்கத்தில் உள்ளது.",
            "எல்லாம் ஏற்கனவே தயார்!",
        ),
        Kind.DONE to listOf(
            "நீங்கள் செய்துவிட்டீர்கள்! அருமை!",
            "முடிந்தது! நீங்களே செய்தீர்கள்.",
            "சூப்பர். சரியாக வேலை செய்தது!",
        ),
    )

    // NEEDS NATIVE REVIEW
    private val hi = mapOf(
        Kind.ALREADY_DONE to listOf(
            "यह पहले से हो चुका है। कुछ बदलने की ज़रूरत नहीं!",
            "अच्छी ख़बर: यह पहले से चालू है।",
            "सब पहले से तैयार है!",
        ),
        Kind.DONE to listOf(
            "आपने कर दिखाया! शाबाश!",
            "हो गया! आपने ख़ुद किया।",
            "बहुत बढ़िया। काम हो गया!",
        ),
    )

    // NEEDS NATIVE REVIEW
    private val kn = mapOf(
        Kind.ALREADY_DONE to listOf(
            "ಇದು ಈಗಾಗಲೇ ಆಗಿದೆ. ಏನನ್ನೂ ಬದಲಾಯಿಸಬೇಕಿಲ್ಲ!",
            "ಒಳ್ಳೆಯ ಸುದ್ದಿ: ಇದು ಈಗಾಗಲೇ ಆನ್ ಆಗಿದೆ.",
            "ಎಲ್ಲವೂ ಈಗಾಗಲೇ ಸಿದ್ಧವಾಗಿದೆ!",
        ),
        Kind.DONE to listOf(
            "ನೀವು ಮಾಡಿದಿರಿ! ಭೇಷ್!",
            "ಆಯಿತು! ನೀವೇ ಮಾಡಿದಿರಿ.",
            "ತುಂಬಾ ಚೆನ್ನಾಗಿದೆ. ಕೆಲಸ ಆಯಿತು!",
        ),
    )

    // NEEDS NATIVE REVIEW
    private val te = mapOf(
        Kind.ALREADY_DONE to listOf(
            "ఇది ఇప్పటికే అయిపోయింది. ఏమీ మార్చాల్సిన అవసరం లేదు!",
            "మంచి వార్త: ఇది ఇప్పటికే ఆన్‌లో ఉంది.",
            "అంతా ఇప్పటికే సిద్ధంగా ఉంది!",
        ),
        Kind.DONE to listOf(
            "మీరు చేశారు! శభాష్!",
            "అయిపోయింది! మీరే చేశారు.",
            "చాలా బాగుంది. పని అయింది!",
        ),
    )

    // NEEDS NATIVE REVIEW
    private val ml = mapOf(
        Kind.ALREADY_DONE to listOf(
            "ഇത് ഇതിനകം കഴിഞ്ഞതാണ്. ഒന്നും മാറ്റേണ്ടതില്ല!",
            "നല്ല വാർത്ത: ഇത് ഇതിനകം ഓൺ ആണ്.",
            "എല്ലാം ഇതിനകം തയ്യാറാണ്!",
        ),
        Kind.DONE to listOf(
            "നിങ്ങൾ ചെയ്തു! കൊള്ളാം!",
            "കഴിഞ്ഞു! നിങ്ങൾ തന്നെ ചെയ്തു.",
            "വളരെ നന്നായി. അത് ശരിയായി!",
        ),
    )

    private fun table(lang: String) = when (GuidedStrings.normalizeLang(lang)) {
        "ta" -> ta
        "hi" -> hi
        "kn" -> kn
        "te" -> te
        "ml" -> ml
        else -> en
    }

    /** The second ALREADY_DONE line says "already on", so it is left out unless the user asked for on. */
    fun message(kind: Kind, lang: String, variant: Int, askedForOn: Boolean = true): String {
        val all = table(lang).getValue(kind)
        val lines = if (kind == Kind.ALREADY_DONE && !askedForOn) all.filterIndexed { i, _ -> i != ALREADY_ON_LINE } else all
        return lines[Math.floorMod(variant, lines.size)]
    }

    private const val ALREADY_ON_LINE = 1

    // NEEDS NATIVE REVIEW
    private val question = mapOf(
        "en" to "Did it work?",
        "ta" to "அது வேலை செய்ததா?",
        "hi" to "क्या काम हो गया?",
        "kn" to "ಅದು ಕೆಲಸ ಮಾಡಿತೇ?",
        "te" to "అది పని చేసిందా?",
        "ml" to "അത് ശരിയായോ?",
    )

    /** Asked when the phone cannot prove that the task is done. */
    fun didItWork(lang: String): String = question.getValue(GuidedStrings.normalizeLang(lang).takeIf { it in question } ?: "en")

    fun yesLabel(lang: String) = when (GuidedStrings.normalizeLang(lang)) {
        "ta" -> "ஆம்"
        "hi" -> "हाँ"
        "kn" -> "ಹೌದು"
        "te" -> "అవును"
        "ml" -> "അതെ"
        else -> "Yes"
    }

    fun doneLabel(lang: String) = when (GuidedStrings.normalizeLang(lang)) {
        "ta" -> "சரி"
        "hi" -> "ठीक है"
        "kn" -> "ಸರಿ"
        "te" -> "సరే"
        "ml" -> "ശരി"
        else -> "Done"
    }

    fun showAgainLabel(lang: String) = when (GuidedStrings.normalizeLang(lang)) {
        "ta" -> "மீண்டும் காட்டு"
        "hi" -> "फिर से दिखाएँ"
        "kn" -> "ಮತ್ತೆ ತೋರಿಸಿ"
        "te" -> "మళ్ళీ చూపించు"
        "ml" -> "വീണ്ടും കാണിക്കൂ"
        else -> "Show me how again"
    }

    /** Text for TTS: emoji and other symbols outside the BMP removed. */
    fun forSpeech(text: String): String {
        val sb = StringBuilder()
        var i = 0
        while (i < text.length) {
            val cp = text.codePointAt(i)
            val keep = cp < 0x10000 && Character.getType(cp) != Character.OTHER_SYMBOL.toInt() &&
                cp != 0xFE0F && cp != 0x200D
            if (keep) sb.appendCodePoint(cp)
            i += Character.charCount(cp)
        }
        return sb.toString().replace(Regex("\\s+"), " ").trim()
    }

    /** Every fixed line, for the startup TTS warm-up cache. */
    fun allSpokenLines(): List<String> =
        listOf(en, ta, hi, kn, te, ml).flatMap { t -> Kind.values().flatMap { t.getValue(it) } }.map(::forSpeech) +
            question.values
}
