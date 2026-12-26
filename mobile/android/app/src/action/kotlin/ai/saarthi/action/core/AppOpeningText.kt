package ai.saarthi.action.core

/**
 * What Guide says while the user opens an app; {x} is the app's name as the phone shows it.
 * NEEDS NATIVE REVIEW: kn, te and ml. Speech and screen use the same words.
 */
object AppOpeningText {
    enum class Line {
        OPEN, TAP, OFFER, OPENING, WRONG_APP, GO_HOME, SWIPE_UP, MORE_UP, MORE_LEFT, SEARCH, NOT_INSTALLED,

        // Buttons.
        CANT_FIND, YES_OPEN, NO_SHOW, YES, NO, TALK, LISTENING,
    }

    private fun texts(en: String, ta: String, mixed: String, hi: String, kn: String, te: String, ml: String) =
        mapOf("en" to en, "ta" to ta, "ta_mixed" to mixed, "hi" to hi, "kn" to kn, "te" to te, "ml" to ml)

    private val TEXT: Map<Line, Map<String, String>> = mapOf(
        Line.OPEN to texts(
            "Open {x}.", "{x} திறங்கள்.", "{x} open pannunga.", "{x} खोलिए।", "{x} ತೆರೆಯಿರಿ.", "{x} తెరవండి.", "{x} തുറക്കൂ.",
        ),
        Line.TAP to texts(
            "Tap {x}.", "{x} ஐத் தட்டுங்கள்.", "{x} tap pannunga.", "{x} पर टैप कीजिए।", "{x} ಒತ್ತಿ.", "{x} నొక్కండి.", "{x} അമർത്തൂ.",
        ),
        Line.OFFER to texts(
            "Shall I open {x} for you?",
            "உங்களுக்காக {x} ஐ நான் திறக்கட்டுமா?",
            "Ungalukku naan {x} open pannattuma?",
            "क्या मैं आपके लिए {x} खोल दूँ?",
            "ನಿಮಗಾಗಿ ನಾನು {x} ತೆರೆಯಲೇ?",
            "మీ కోసం నేను {x} తెరవనా?",
            "നിങ്ങൾക്കായി ഞാൻ {x} തുറക്കട്ടെ?",
        ),
        Line.OPENING to texts(
            "Opening {x}.", "{x} ஐத் திறக்கிறேன்.", "{x} open panren.", "{x} खोल रहा हूँ।", "{x} ತೆರೆಯುತ್ತಿದ್ದೇನೆ.",
            "{x} తెరుస్తున్నాను.", "{x} തുറക്കുന്നു.",
        ),
        Line.WRONG_APP to texts(
            "This is not {x}. Go back and open {x}.",
            "இது {x} இல்லை. பின்னால் சென்று {x} திறங்கள்.",
            "Idhu {x} illa. Back poi {x} open pannunga.",
            "यह {x} नहीं है। वापस जाकर {x} खोलिए।",
            "ಇದು {x} ಅಲ್ಲ. ಹಿಂದೆ ಹೋಗಿ {x} ತೆರೆಯಿರಿ.",
            "ఇది {x} కాదు. వెనక్కి వెళ్ళి {x} తెరవండి.",
            "ഇത് {x} അല്ല. തിരികെ പോയി {x} തുറക്കൂ.",
        ),
        Line.GO_HOME to texts(
            "Go to your home screen.",
            "முகப்புத் திரைக்குச் செல்லுங்கள்.",
            "Home screen-ku ponga.",
            "होम स्क्रीन पर जाइए।",
            "ಹೋಮ್ ಸ್ಕ್ರೀನ್‌ಗೆ ಹೋಗಿ.",
            "హోమ్ స్క్రీన్‌కు వెళ్ళండి.",
            "ഹോം സ്ക്രീനിലേക്ക് പോകൂ.",
        ),
        Line.SWIPE_UP to texts(
            "Swipe up to see all your apps.",
            "எல்லா ஆப்களையும் பார்க்க மேலே ஸ்வைப் செய்யுங்கள்.",
            "Ella app-um paaka mela swipe pannunga.",
            "सारे ऐप देखने के लिए ऊपर स्वाइप कीजिए।",
            "ಎಲ್ಲಾ ಆ್ಯಪ್‌ಗಳನ್ನು ನೋಡಲು ಮೇಲಕ್ಕೆ ಸ್ವೈಪ್ ಮಾಡಿ.",
            "అన్ని యాప్‌లు చూడటానికి పైకి స్వైప్ చేయండి.",
            "എല്ലാ ആപ്പുകളും കാണാൻ മുകളിലേക്ക് സ്വൈപ്പ് ചെയ്യൂ.",
        ),
        Line.MORE_UP to texts(
            "Swipe up to see more apps.",
            "மேலும் ஆப்களைப் பார்க்க மேலே ஸ்வைப் செய்யுங்கள்.",
            "Innum app paaka mela swipe pannunga.",
            "और ऐप देखने के लिए ऊपर स्वाइप कीजिए।",
            "ಇನ್ನಷ್ಟು ಆ್ಯಪ್‌ಗಳನ್ನು ನೋಡಲು ಮೇಲಕ್ಕೆ ಸ್ವೈಪ್ ಮಾಡಿ.",
            "మరిన్ని యాప్‌లు చూడటానికి పైకి స్వైప్ చేయండి.",
            "കൂടുതൽ ആപ്പുകൾ കാണാൻ മുകളിലേക്ക് സ്വൈപ്പ് ചെയ്യൂ.",
        ),
        Line.MORE_LEFT to texts(
            "Swipe left to see more apps.",
            "மேலும் ஆப்களைப் பார்க்க இடது பக்கம் ஸ்வைப் செய்யுங்கள்.",
            "Innum app paaka left-la swipe pannunga.",
            "और ऐप देखने के लिए बाईं ओर स्वाइप कीजिए।",
            "ಇನ್ನಷ್ಟು ಆ್ಯಪ್‌ಗಳನ್ನು ನೋಡಲು ಎಡಕ್ಕೆ ಸ್ವೈಪ್ ಮಾಡಿ.",
            "మరిన్ని యాప్‌లు చూడటానికి ఎడమకు స్వైప్ చేయండి.",
            "കൂടുതൽ ആപ്പുകൾ കാണാൻ ഇടത്തേക്ക് സ്വൈപ്പ് ചെയ്യൂ.",
        ),
        Line.SEARCH to texts(
            "Tap here and type {x}.",
            "இங்கே தட்டி {x} என்று டைப் செய்யுங்கள்.",
            "Inga tap panni {x} nu type pannunga.",
            "यहाँ टैप करके {x} लिखिए।",
            "ಇಲ್ಲಿ ಒತ್ತಿ {x} ಎಂದು ಟೈಪ್ ಮಾಡಿ.",
            "ఇక్కడ నొక్కి {x} అని టైప్ చేయండి.",
            "ഇവിടെ അമർത്തി {x} എന്ന് ടൈപ്പ് ചെയ്യൂ.",
        ),
        Line.NOT_INSTALLED to texts(
            "{x} is not on this phone. Shall I show you how to get it?",
            "{x} இந்த ஃபோனில் இல்லை. அதை எப்படிப் பெறுவது என்று காட்டட்டுமா?",
            "{x} indha phone-la illa. Adha epdi vaangradhu nu kaattattuma?",
            "{x} इस फ़ोन में नहीं है। क्या मैं दिखाऊँ कि इसे कैसे लें?",
            "{x} ಈ ಫೋನ್‌ನಲ್ಲಿ ಇಲ್ಲ. ಅದನ್ನು ಪಡೆಯುವುದು ಹೇಗೆ ಎಂದು ತೋರಿಸಲೇ?",
            "{x} ఈ ఫోన్‌లో లేదు. దాన్ని ఎలా పొందాలో చూపించనా?",
            "{x} ഈ ഫോണിൽ ഇല്ല. അത് എങ്ങനെ കിട്ടുമെന്ന് കാണിക്കട്ടെ?",
        ),
        Line.CANT_FIND to texts(
            "I can't find it", "கிடைக்கவில்லை", "Kidaikkala", "मुझे नहीं मिल रहा", "ನನಗೆ ಸಿಗುತ್ತಿಲ್ಲ", "నాకు కనిపించడం లేదు", "എനിക്ക് കാണുന്നില്ല",
        ),
        Line.YES_OPEN to texts(
            "Yes, open it", "ஆம், திறக்கவும்", "Aama, open pannunga", "हाँ, खोल दो", "ಹೌದು, ತೆರೆಯಿರಿ", "అవును, తెరవండి", "അതെ, തുറക്കൂ",
        ),
        Line.NO_SHOW to texts(
            "No, show me", "வேண்டாம், காட்டுங்கள்", "Vendaam, kaattunga", "नहीं, मुझे दिखाओ", "ಬೇಡ, ತೋರಿಸಿ", "వద్దు, చూపించండి", "വേണ്ട, കാണിച്ചു തരൂ",
        ),
        Line.YES to texts("Yes, show me", "ஆம், காட்டுங்கள்", "Aama, kaattunga", "हाँ, दिखाओ", "ಹೌದು, ತೋರಿಸಿ", "అవును, చూపించండి", "അതെ, കാണിക്കൂ"),
        Line.NO to texts("No", "வேண்டாம்", "Vendaam", "नहीं", "ಬೇಡ", "వద్దు", "വേണ്ട"),
        Line.TALK to texts("Talk", "பேசுங்கள்", "Pesunga", "बोलिए", "ಮಾತನಾಡಿ", "మాట్లాడండి", "സംസാരിക്കൂ"),
        Line.LISTENING to texts(
            "I am listening…", "கேட்கிறேன்…", "Ketkiren…", "मैं सुन रहा हूँ…", "ಕೇಳುತ್ತಿದ್ದೇನೆ…", "వింటున్నాను…", "കേൾക്കുന്നു…",
        ),
    )

    fun get(line: Line, language: String, app: String = ""): String {
        val forLine = TEXT.getValue(line)
        return (forLine[language] ?: forLine.getValue("en")).replace("{x}", app)
    }
}
