package ai.saarthi.voice

/**
 * What an answer to "Anything else?" means once a guide is finished.
 * Kannada, Telugu, Malayalam phrases: NEEDS NATIVE REVIEW.
 */
enum class AfterGuideAnswer {
    /** "No", "that's all": end without another word. */
    END,

    /** A bare "yes": ask what it is. */
    YES,

    /** Anything else is the next request. */
    REQUEST,
    ;

    companion object {
        private val closings = setOf(
            "no thanks", "no thank you", "nothing", "nothing else", "that's all", "thats all", "that is all",
            "enough", "bye", "goodbye", "thanks", "thank you", "thank you enough",
            "போதும்", "podhum", "ஒன்றும் இல்லை", "ஒன்னும் இல்ல", "onnum illa", "நன்றி", "nandri", "வேணாம்", "venaam",
            "बस", "bas", "कुछ नहीं", "kuch nahi", "और कुछ नहीं", "aur kuch nahi", "नहीं बस", "धन्यवाद", "शुक्रिया", "dhanyavaad", "shukriya",
            "ಸಾಕು", "saaku", "ಏನೂ ಇಲ್ಲ", "ಏನು ಬೇಡ", "ಧನ್ಯವಾದ", "ಧನ್ಯವಾದಗಳು",
            "చాలు", "chaalu", "ఏమీ లేదు", "ఏమీ వద్దు", "ధన్యవాదాలు",
            "മതി", "mathi", "ഒന്നുമില്ല", "ഒന്നും വേണ്ട", "നന്ദി", "nanni",
        )
        private val punctuation = Regex("[.,!?।]+")
        private val spaces = Regex("\\s+")

        fun of(text: String): AfterGuideAnswer {
            val said = text.lowercase().replace('’', '\'').replace(punctuation, " ").trim().replace(spaces, " ")
            if (said in closings) return END
            return when (ControlGrammar.match(said)) {
                ControlGrammar.Command.NO, ControlGrammar.Command.STOP, ControlGrammar.Command.DONE -> END
                ControlGrammar.Command.YES -> YES
                else -> REQUEST
            }
        }
    }
}
