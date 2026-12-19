package ai.saarthi.action.core

/**
 * Overlay text in the user's Saarthi language (not the phone's system language). Kept in code, not
 * in resources, so a Play language split can never drop the Stop button's language.
 * Romanized Tamil ("ta_mixed") uses English (no Tamil script).
 */
object OverlayText {
    enum class Key {
        NAME, STOP, YES, NO, BANNER, CONFIRM_TITLE, WAIT, STARTING, WORKING, WILL_ASK,
        ASK_SEND, ASK_SAVE, YES_SEND, YES_SAVE, TO, EDIT, EDIT_DONE, CANCEL,
    }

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
            "en" to "Saarthi is working for you",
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
        // kn, te and ml below: NEEDS NATIVE REVIEW.
        Key.ASK_SEND to mapOf(
            "en" to "Send this message?",
            "ta" to "இந்தச் செய்தியை அனுப்பட்டுமா?",
            "hi" to "यह संदेश भेजूँ?",
            "kn" to "ಈ ಸಂದೇಶ ಕಳುಹಿಸಲೇ?",
            "te" to "ఈ సందేశం పంపనా?",
            "ml" to "ഈ സന്ദേശം അയക്കട്ടെ?",
        ),
        Key.ASK_SAVE to mapOf(
            "en" to "Save this?",
            "ta" to "இதைச் சேமிக்கட்டுமா?",
            "hi" to "इसे सेव करूँ?",
            "kn" to "ಇದನ್ನು ಉಳಿಸಲೇ?",
            "te" to "దీన్ని సేవ్ చేయనా?",
            "ml" to "ഇത് സേവ് ചെയ്യട്ടെ?",
        ),
        Key.YES_SEND to mapOf(
            "en" to "Yes, send",
            "ta" to "ஆம், அனுப்பு",
            "hi" to "हाँ, भेजो",
            "kn" to "ಹೌದು, ಕಳುಹಿಸು",
            "te" to "అవును, పంపు",
            "ml" to "അതെ, അയയ്ക്കൂ",
        ),
        Key.YES_SAVE to mapOf(
            "en" to "Yes, save",
            "ta" to "ஆம், சேமி",
            "hi" to "हाँ, सेव करो",
            "kn" to "ಹೌದು, ಉಳಿಸು",
            "te" to "అవును, సేవ్ చేయి",
            "ml" to "അതെ, സേവ് ചെയ്യൂ",
        ),
        Key.TO to mapOf(
            "en" to "To: {x}",
            "ta" to "பெறுபவர்: {x}",
            "hi" to "किसे: {x}",
            "kn" to "ಯಾರಿಗೆ: {x}",
            "te" to "ఎవరికి: {x}",
            "ml" to "ആർക്ക്: {x}",
        ),
        Key.WORKING to mapOf(
            "en" to "Working… You can stop anytime.",
            "ta" to "செய்கிறேன்… எப்போது வேண்டுமானாலும் நிறுத்தலாம்.",
            "hi" to "काम कर रहा हूँ… कभी भी रोक सकते हैं।",
            "kn" to "ಮಾಡುತ್ತಿದ್ದೇನೆ… ಯಾವಾಗ ಬೇಕಾದರೂ ನಿಲ್ಲಿಸಬಹುದು.",
            "te" to "చేస్తున్నాను… ఎప్పుడైనా ఆపవచ్చు.",
            "ml" to "ചെയ്യുന്നു… എപ്പോൾ വേണമെങ്കിലും നിർത്താം.",
        ),
        Key.WILL_ASK to mapOf(
            "en" to "Waiting for your confirmation",
            "ta" to "உங்கள் அனுமதிக்குக் காத்திருக்கிறேன்",
            "hi" to "आपकी हाँ का इंतज़ार",
            "kn" to "ನಿಮ್ಮ ಒಪ್ಪಿಗೆಗಾಗಿ ಕಾಯುವುದು",
            "te" to "మీ అనుమతి కోసం వేచి ఉండటం",
            "ml" to "നിങ്ങളുടെ സമ്മതത്തിനായി കാത്തിരിക്കുന്നു",
        ),
        Key.STARTING to mapOf(
            "en" to "Starting…",
            "ta" to "தொடங்குகிறேன்…",
            "hi" to "शुरू कर रहा हूँ…",
            "kn" to "ಪ್ರಾರಂಭಿಸುತ್ತಿದ್ದೇನೆ…",
            "te" to "ప్రారంభిస్తున్నాను…",
            "ml" to "തുടങ്ങുന്നു…",
        ),
        Key.EDIT to mapOf(
            "en" to "Change the message",
            "ta" to "செய்தியை மாற்று",
            "hi" to "संदेश बदलें",
            "kn" to "ಸಂದೇಶ ಬದಲಿಸಿ",
            "te" to "సందేశం మార్చండి",
            "ml" to "സന്ദേശം മാറ്റുക",
        ),
        Key.EDIT_DONE to mapOf(
            "en" to "Done",
            "ta" to "முடிந்தது",
            "hi" to "हो गया",
            "kn" to "ಆಯಿತು",
            "te" to "అయింది",
            "ml" to "കഴിഞ്ഞു",
        ),
        Key.CANCEL to mapOf(
            "en" to "Cancel",
            "ta" to "ரத்து செய்",
            "hi" to "रद्द करें",
            "kn" to "ರದ್ದುಮಾಡಿ",
            "te" to "రద్దు చేయి",
            "ml" to "റദ്ദാക്കുക",
        ),
        Key.NAME to mapOf(
            "en" to "Saarthi",
            "ta" to "சாரதி",
            "hi" to "सारथी",
            "kn" to "ಸಾರಥಿ",
            "te" to "సారథి",
            "ml" to "സാരഥി",
        ),
    )

    fun get(key: Key, language: String): String {
        val forKey = TEXT.getValue(key)
        return forKey[language] ?: forKey.getValue("en")
    }
}
