package ai.saarthi.action.core

/**
 * Overlay text in the user's Saarthi language (not the phone's system language). Kept in code, not
 * in resources, so a Play language split can never drop the Stop button's language.
 * Romanized Tamil ("ta_mixed") uses English (no Tamil script).
 */
object OverlayText {
    enum class Key { STOP, YES, NO, BANNER, CONFIRM_TITLE, WAIT }

    private val TEXT: Map<Key, Map<String, String>> = mapOf(
        Key.STOP to mapOf(
            "en" to "Stop",
            "ta" to "நிறுத்து",
            "hi" to "रोकें",
            "kn" to "ನಿಲ್ಲಿಸಿ",
            "te" to "ఆపు",
            "ml" to "നിർത്തുക",
        ),
        Key.YES to mapOf(
            "en" to "Yes, do it",
            "ta" to "ஆம், செய்",
            "hi" to "हाँ, करो",
            "kn" to "ಹೌದು, ಮಾಡು",
            "te" to "అవును, చేయి",
            "ml" to "അതെ, ചെയ്യൂ",
        ),
        Key.NO to mapOf(
            "en" to "No",
            "ta" to "வேண்டாம்",
            "hi" to "नहीं",
            "kn" to "ಬೇಡ",
            "te" to "వద్దు",
            "ml" to "വേണ്ട",
        ),
        Key.BANNER to mapOf(
            "en" to "Saarthi is doing this for you",
            "ta" to "சாரதி உங்களுக்காக செய்கிறது",
            "hi" to "सारथी आपके लिए यह कर रहा है",
            "kn" to "ಸಾರಥಿ ನಿಮಗಾಗಿ ಇದನ್ನು ಮಾಡುತ್ತಿದೆ",
            "te" to "సారథి మీ కోసం ఇది చేస్తోంది",
            "ml" to "സാരഥി നിങ്ങൾക്കായി ഇത് ചെയ്യുന്നു",
        ),
        Key.CONFIRM_TITLE to mapOf(
            "en" to "Shall I do this?",
            "ta" to "இதைச் செய்யட்டுமா?",
            "hi" to "क्या मैं यह करूँ?",
            "kn" to "ಇದನ್ನು ಮಾಡಲೇ?",
            "te" to "ఇది చేయనా?",
            "ml" to "ഇത് ചെയ്യട്ടെ?",
        ),
        Key.WAIT to mapOf(
            "en" to "One moment.",
            "ta" to "ஒரு நிமிடம்.",
            "hi" to "एक क्षण।",
            "kn" to "ಒಂದು ಕ್ಷಣ.",
            "te" to "ఒక్క క్షణం.",
            "ml" to "ഒരു നിമിഷം.",
        ),
    )

    fun get(key: Key, language: String): String {
        val forKey = TEXT.getValue(key)
        return forKey[language] ?: forKey.getValue("en")
    }
}
