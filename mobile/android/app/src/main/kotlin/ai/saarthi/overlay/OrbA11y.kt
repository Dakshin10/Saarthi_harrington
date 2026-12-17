package ai.saarthi.overlay

/** U17b (B-13): what TalkBack says for the floating orb. Pure strings, EN / TA / HI. */
object OrbA11y {
    fun label(lang: String, resume: Boolean): String = when (GuidedStrings.normalizeLang(lang)) {
        "ta" -> if (resume) "சாரதி வழிகாட்டல் இடைநிறுத்தப்பட்டது. உங்கள் பணிக்குத் திரும்ப இருமுறை தட்டவும்."
        else "சாரதி. சாரதியைத் திறக்க இருமுறை தட்டவும்."
        "hi" -> if (resume) "सारथी मार्गदर्शन रुका है। अपने काम पर लौटने के लिए दो बार टैप करें।"
        else "सारथी। सारथी खोलने के लिए दो बार टैप करें।"
        "kn" -> if (resume) "ಸಾರಥಿ ಮಾರ್ಗದರ್ಶನ ತಡೆಹಿಡಿಯಲಾಗಿದೆ. ನಿಮ್ಮ ಕೆಲಸಕ್ಕೆ ಮರಳಲು ಎರಡು ಬಾರಿ ಒತ್ತಿ."
        else "ಸಾರಥಿ. ಸಾರಥಿ ತೆರೆಯಲು ಎರಡು ಬಾರಿ ಒತ್ತಿ."
        "te" -> if (resume) "సారథి గైడ్ ఆగి ఉంది. మీ పనికి తిరిగి వెళ్ళడానికి రెండుసార్లు నొక్కండి."
        else "సారథి. సారథిని తెరవడానికి రెండుసార్లు నొక్కండి."
        "ml" -> if (resume) "സാരഥി ഗൈഡ് താൽക്കാലികമായി നിർത്തിയിരിക്കുന്നു. നിങ്ങളുടെ ജോലിയിലേക്ക് മടങ്ങാൻ രണ്ടുതവണ തൊടൂ."
        else "സാരഥി. സാരഥി തുറക്കാൻ രണ്ടുതവണ തൊടൂ."
        else -> if (resume) "Saarthi guide is paused. Double-tap to go back to your task."
        else "Saarthi. Double-tap to open Saarthi."
    }

    fun stateText(lang: String, state: MicBubbleView.BubbleState): String {
        val l = GuidedStrings.normalizeLang(lang)
        return when (state) {
            MicBubbleView.BubbleState.IDLE -> pick(l, "Ready", "தயார்", "तैयार", "ಸಿದ್ಧ", "సిద్ధం", "തയ്യാർ")
            MicBubbleView.BubbleState.LISTENING -> pick(l, "Listening", "கேட்கிறது", "सुन रहा है", "ಕೇಳುತ್ತಿದೆ", "వింటోంది", "കേൾക്കുന്നു")
            MicBubbleView.BubbleState.THINKING -> pick(l, "Thinking", "யோசிக்கிறது", "सोच रहा है", "ಯೋಚಿಸುತ್ತಿದೆ", "ఆలోచిస్తోంది", "ആലോചിക്കുന്നു")
            MicBubbleView.BubbleState.SPEAKING -> pick(l, "Speaking", "பேசுகிறது", "बोल रहा है", "ಮಾತನಾಡುತ್ತಿದೆ", "మాట్లాడుతోంది", "സംസാരിക്കുന്നു")
        }
    }

    fun moveAction(lang: String): String =
        pick(GuidedStrings.normalizeLang(lang), "Move to the other side", "மறுபக்கம் நகர்த்து", "दूसरी तरफ़ ले जाएँ", "ಇನ್ನೊಂದು ಬದಿಗೆ ಸರಿಸಿ", "మరో వైపుకు జరపండి", "മറുവശത്തേക്ക് നീക്കുക")

    fun circleAction(lang: String): String =
        pick(GuidedStrings.normalizeLang(lang), "Ask about something on screen", "திரையில் உள்ளதைப் பற்றி கேள்", "स्क्रीन पर किसी चीज़ के बारे में पूछें", "ಪರದೆಯಲ್ಲಿರುವ ಯಾವುದರ ಬಗ್ಗೆಯಾದರೂ ಕೇಳಿ", "స్క్రీన్‌పై ఉన్నదాని గురించి అడగండి", "സ്ക്രീനിലുള്ള എന്തിനെക്കുറിച്ചും ചോദിക്കൂ")

    private fun pick(l: String, en: String, ta: String, hi: String, kn: String, te: String, ml: String) =
        GuidedStrings.pick(l, en, ta, hi, kn, te, ml)
}
