package ai.saarthi.voice

/**
 * Decides where one spoken utterance goes, in a fixed order (SPEECH_CONVERSATION_PROMPT, step 1):
 * 1. safety (scam, OTP, money): warning, never anything else;
 * 2. medicine: answered on the phone, never sent anywhere;
 * 3. guide controls ("repeat", "where is it?", "I can't find it") while a guide runs;
 * 4. screen shortcuts are the Flutter main screen's job (voice_screen_router.dart);
 * 5. otherwise: during a guide, a new task (confirm first) or a question for the backend;
 *    outside a guide, a new request for the backend.
 * Pure Kotlin: the checks that need Android or app state are passed in.
 */
class UtteranceRouter(
    private val isSafetyRisk: (String) -> Boolean,
    private val isMedicine: (String) -> Boolean,
) {
    sealed interface Route {
        data object Safety : Route
        data object Medicine : Route
        data class Control(val command: ControlGrammar.Command) : Route
        /** A new task mid-guide: ask "stop this guide and start the new one?" first. */
        data object TaskSwitch : Route
        /** An open question mid-guide: short spoken answer, then the step again. */
        data object AskDuringGuide : Route
        /** Outside a guide: a new request for the backend. */
        data object NewRequest : Route
        data object Empty : Route
    }

    fun route(text: String, guideActive: Boolean): Route {
        val t = text.trim()
        if (t.isEmpty()) return Route.Empty
        if (isSafetyRisk(t)) return Route.Safety
        if (isMedicine(t)) return Route.Medicine
        if (guideActive) {
            ControlGrammar.match(t)?.let { return Route.Control(it) }
            return if (TaskSwitchDetector.isNewTask(t)) Route.TaskSwitch else Route.AskDuringGuide
        }
        return Route.NewRequest
    }
}

/**
 * A request for a different task ("actually, call my son", "open YouTube") as opposed to a
 * question about the current screen ("what is this button?"). Questions always win.
 * Tamil, Hindi, Kannada, Telugu, Malayalam cues: NEEDS NATIVE REVIEW.
 */
object TaskSwitchDetector {
    private val questionStart = Regex(
        "^(what|why|how|where|which|who|whose|is|are|does|do|can|could|should|will|kya|kyun|kaise|kahan|kaun|" +
            "enna|yen|eppadi|enga|edhu|yaavudu|yake|hege|elli|enti|enduku|ela|ekkada|enthu|enthina|engane|evide)\\b|" +
            "^(क्या|क्यों|कैसे|कहाँ|कहां|कौन|என்ன|ஏன்|எப்படி|எங்கே|எது|ಏನು|ಯಾಕೆ|ಹೇಗೆ|ಎಲ್ಲಿ|ఏమి|ఎందుకు|ఎలా|ఎక్కడ|എന്ത്|എന്തിന്|എങ്ങനെ|എവിടെ)",
        RegexOption.IGNORE_CASE,
    )

    private val taskCue = Regex(
        "\\b(actually|instead|i want to|i want|i need to|let'?s|help me|open|call|send|play|turn on|turn off|" +
            "switch on|switch off|search|book|start|show me how|" +
            "kholo|khol do|chalao|call karo|bhejo|chahiye|lagao|" +
            "thira|thirakka|call pannu|anuppu|venum|podu|" +
            "tere|kalisu|beku|teruvu|pampu|kavali|thurakk|ayakk|venam)\\b|" +
            "खोलो|खोल दो|चलाओ|कॉल करो|भेजो|चाहिए|लगाओ|திற|அனுப்பு|வேணும்|போடு|ತೆರೆ|ಕಳುಹಿಸು|ಬೇಕು|తెరువు|పంపు|కావాలి|തുറക്ക|അയക്ക|വേണം",
        RegexOption.IGNORE_CASE,
    )

    fun isNewTask(text: String): Boolean {
        val t = text.trim()
        if (t.isEmpty() || t.endsWith("?") || questionStart.containsMatchIn(t)) return false
        return taskCue.containsMatchIn(t)
    }
}
