package ai.saarthi.session

import ai.saarthi.net.model.StepAction
import ai.saarthi.overlay.GuidedStrings

/**
 * U13 — success is celebrated only with evidence observed on the phone (docs/GUIDANCE_CYCLE.md rule 5).
 * A server "complete" is accepted only when the goal post also holds on a fresh local snapshot;
 * otherwise Saarthi ends honestly, without praise or a success tick. A tap on the target is not
 * success by itself.
 */
object CompletionGate {
    enum class Source {
        /** GuidanceSessionController / PathVerifier saw the goal post on a settled snapshot. */
        ENGINE_GOAL_POST,
        /** The recipe navigator saw the final step's postcondition (screen or foreground package). */
        PHONE_POSTCONDITION,
        /** The backend live agent said the task is complete. */
        SERVER_DIRECTIVE,
        /**
         * Gemini saw the wanted ON/OFF state on this phone's own screenshot, with named evidence, and the
         * accessibility tree did not contradict it ([ai.saarthi.perception.VisualStateGate]). Refused when a
         * local check says the goal does not hold.
         */
        VISUAL_STATE,
    }

    enum class Outcome { VERIFIED, UNVERIFIED }

    /** U13: no tick on a bare tap; the tick appears on a verified step advance. */
    const val showTickOnTap = false

    fun decide(source: Source, localGoalHolds: Boolean?): Outcome = when (source) {
        Source.ENGINE_GOAL_POST, Source.PHONE_POSTCONDITION -> Outcome.VERIFIED
        Source.SERVER_DIRECTIVE -> if (localGoalHolds == true) Outcome.VERIFIED else Outcome.UNVERIFIED
        Source.VISUAL_STATE -> if (localGoalHolds == false) Outcome.UNVERIFIED else Outcome.VERIFIED
    }

    fun unverifiedText(lang: String): String = when (GuidedStrings.normalizeLang(lang)) {
        "ta" -> "முடிந்ததா என்று என்னால் உறுதிசெய்ய முடியவில்லை. திரையைச் சரிபார்க்கவும்."
        "hi" -> "मैं पक्का नहीं कर पा रहा कि काम पूरा हुआ। कृपया स्क्रीन देख लीजिए।"
        "kn" -> "ಕೆಲಸ ಮುಗಿದಿದೆಯೇ ಎಂದು ನನಗೆ ಖಚಿತಪಡಿಸಲು ಆಗುತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಪರದೆಯನ್ನು ನೋಡಿ."
        "te" -> "పని పూర్తయిందో లేదో నేను నిర్ధారించలేకపోతున్నాను. దయచేసి స్క్రీన్ చూడండి."
        "ml" -> "ജോലി കഴിഞ്ഞോ എന്ന് എനിക്ക് ഉറപ്പിക്കാൻ കഴിയുന്നില്ല. ദയവായി സ്ക്രീൻ നോക്കൂ."
        else -> "I can't confirm it's finished. Please check the screen."
    }

    /** Plain-words hint for steps that need a gesture other than a tap. */
    fun gestureHint(action: StepAction, lang: String): String? {
        val l = GuidedStrings.normalizeLang(lang)
        return when (action) {
            StepAction.LONG_PRESS -> when (l) {
                "ta" -> "ஏதாவது மாறும் வரை அழுத்திப் பிடியுங்கள்."
                "hi" -> "कुछ बदलने तक दबाकर रखें।"
                "kn" -> "ಏನಾದರೂ ಬದಲಾಗುವವರೆಗೆ ಒತ್ತಿ ಹಿಡಿಯಿರಿ."
                "te" -> "ఏదైనా మారే వరకు నొక్కి పట్టుకోండి."
                "ml" -> "എന്തെങ്കിലും മാറുന്നതുവരെ അമർത്തിപ്പിടിക്കൂ."
                else -> "Press and hold until something changes."
            }
            StepAction.SWIPE -> when (l) {
                "ta" -> "குறிக்கப்பட்ட பகுதியில் விரலை வைத்து ஸ்வைப் செய்யுங்கள்."
                "hi" -> "चिह्नित जगह पर उंगली रखकर स्वाइप करें।"
                "kn" -> "ಗುರುತಿಸಿದ ಭಾಗದ ಮೇಲೆ ಬೆರಳು ಇಟ್ಟು ಸ್ವೈಪ್ ಮಾಡಿ."
                "te" -> "గుర్తు పెట్టిన చోట వేలు ఉంచి స్వైప్ చేయండి."
                "ml" -> "അടയാളപ്പെടുത്തിയ ഭാഗത്ത് വിരൽ വെച്ച് സ്വൈപ്പ് ചെയ്യൂ."
                else -> "Put your finger on the marked area and swipe."
            }
            else -> null
        }
    }
}
