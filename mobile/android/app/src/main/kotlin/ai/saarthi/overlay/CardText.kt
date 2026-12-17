package ai.saarthi.overlay

import ai.saarthi.net.model.StepAction

/**
 * Phase 1b A8 — the instruction card's title and reason line, built on the phone from the control
 * that is actually highlighted ([label] is its on-screen text) and the step's action, in the app's
 * language. Never the recipe caption, which is English and can name the previous screen's row.
 *
 * Tamil and Hindi strings: NEEDS NATIVE REVIEW.
 */
object CardText {
    private const val MAX_LABEL_WORDS = 6

    private fun t(lang: String, en: String, ta: String, hi: String, kn: String, te: String, ml: String) =
        GuidedStrings.pick(lang, en, ta, hi, kn, te, ml)

    private fun clean(label: String?): String? =
        label?.trim()?.takeIf { it.isNotEmpty() }?.let { CalloutText.shorten(it, MAX_LABEL_WORDS) }

    /** Short imperative naming the highlighted control. Falls back to the localized instruction. */
    fun title(action: StepAction, label: String?, lang: String, instruction: String?): String {
        val l = clean(label)
            ?: return instruction?.trim()?.takeIf { it.isNotEmpty() } ?: t(lang, "Tap here", "இங்கே தட்டவும்", "यहाँ दबाएँ", "ಇಲ್ಲಿ ಒತ್ತಿ", "ఇక్కడ నొక్కండి", "ഇവിടെ തൊടൂ")
        return when (action) {
            StepAction.TOGGLE -> t(lang, "Tap the $l switch", "$l சுவிட்சைத் தட்டவும்", "$l का स्विच दबाएँ", "$l ಸ್ವಿಚ್ ಒತ್ತಿ", "$l స్విచ్ నొక్కండి", "$l സ്വിച്ച് തൊടൂ")
            StepAction.LONG_PRESS -> t(lang, "Press and hold $l", "$l-ஐ அழுத்திப் பிடியுங்கள்", "$l को दबाकर रखें", "$l ಅನ್ನು ಒತ್ತಿ ಹಿಡಿಯಿರಿ", "$l ను నొక్కి పట్టుకోండి", "$l അമർത്തിപ്പിടിക്കൂ")
            StepAction.SCROLL_TO_FIND -> t(lang, "Scroll to find $l", "$l வரும் வரை உருட்டுங்கள்", "$l मिलने तक स्क्रॉल करें", "$l ಸಿಗುವವರೆಗೆ ಸ್ಕ್ರೋಲ್ ಮಾಡಿ", "$l కనిపించే వరకు స్క్రోల్ చేయండి", "$l കാണുന്നതുവരെ സ്ക്രോൾ ചെയ്യൂ")
            StepAction.TYPE_TEXT -> t(lang, "Type in $l", "$l-இல் தட்டச்சு செய்யுங்கள்", "$l में लिखें", "$l ನಲ್ಲಿ ಟೈಪ್ ಮಾಡಿ", "$l లో టైప్ చేయండి", "$l-ൽ ടൈപ്പ് ചെയ്യൂ")
            StepAction.SWIPE -> t(lang, "Swipe on $l", "$l-இல் ஸ்வைப் செய்யுங்கள்", "$l पर स्वाइप करें", "$l ಮೇಲೆ ಸ್ವೈಪ್ ಮಾಡಿ", "$l పై స్వైప్ చేయండి", "$l-ൽ സ്വൈപ്പ് ചെയ്യൂ")
            StepAction.TAP -> t(lang, "Tap $l", "$l-ஐத் தட்டவும்", "$l दबाएँ", "$l ಒತ್ತಿ", "$l నొక్కండి", "$l തൊടൂ")
        }
    }

    /** What this kind of control does, so the user knows what to expect. */
    fun reason(action: StepAction, label: String, lang: String): String {
        val l = clean(label) ?: label
        return when (action) {
            StepAction.TOGGLE -> t(
                lang,
                "This switch turns $l on or off.",
                "இந்தச் சுவிட்ச் $l-ஐ இயக்கும் அல்லது நிறுத்தும்.",
                "यह स्विच $l को चालू या बंद करता है।",
                "ಈ ಸ್ವಿಚ್ $l ಅನ್ನು ಆನ್ ಅಥವಾ ಆಫ್ ಮಾಡುತ್ತದೆ.",
                "ఈ స్విచ్ $l ను ఆన్ లేదా ఆఫ్ చేస్తుంది.",
                "ഈ സ്വിച്ച് $l ഓൺ അല്ലെങ്കിൽ ഓഫ് ആക്കുന്നു.",
            )
            StepAction.LONG_PRESS -> t(
                lang,
                "Keep your finger on $l until something changes.",
                "ஏதாவது மாறும் வரை $l மீது விரலை வைத்திருங்கள்.",
                "कुछ बदलने तक $l पर उंगली रखे रहें।",
                "ಏನಾದರೂ ಬದಲಾಗುವವರೆಗೆ $l ಮೇಲೆ ಬೆರಳು ಇಟ್ಟಿರಿ.",
                "ఏదైనా మారే వరకు $l పై వేలు ఉంచండి.",
                "എന്തെങ്കിലും മാറുന്നതുവരെ $l-ൽ വിരൽ വെച്ചിരിക്കൂ.",
            )
            StepAction.SCROLL_TO_FIND -> t(
                lang,
                "Slide the list until $l comes into view.",
                "$l தெரியும் வரை பட்டியலை நகர்த்துங்கள்.",
                "$l दिखने तक सूची को खिसकाएँ।",
                "$l ಕಾಣುವವರೆಗೆ ಪಟ್ಟಿಯನ್ನು ಸರಿಸಿ.",
                "$l కనిపించే వరకు జాబితాను జరపండి.",
                "$l കാണുന്നതുവരെ ലിസ്റ്റ് നീക്കൂ.",
            )
            StepAction.TYPE_TEXT -> t(
                lang,
                "Tap $l, then type with the keyboard.",
                "$l-ஐத் தட்டி, விசைப்பலகையில் தட்டச்சு செய்யுங்கள்.",
                "$l दबाकर कीबोर्ड से लिखें।",
                "$l ಒತ್ತಿ, ನಂತರ ಕೀಬೋರ್ಡ್‌ನಲ್ಲಿ ಟೈಪ್ ಮಾಡಿ.",
                "$l నొక్కి, తర్వాత కీబోర్డ్‌తో టైప్ చేయండి.",
                "$l തൊട്ട്, എന്നിട്ട് കീബോർഡിൽ ടൈപ്പ് ചെയ്യൂ.",
            )
            StepAction.SWIPE -> t(lang, "Slide your finger across $l.", "$l மீது விரலை நகர்த்துங்கள்.", "$l पर उंगली सरकाएँ।", "$l ಮೇಲೆ ಬೆರಳನ್ನು ಸರಿಸಿ.", "$l పై వేలిని జరపండి.", "$l-ൽ വിരൽ നീക്കൂ.")
            StepAction.TAP -> t(
                lang,
                "Tapping $l opens the next screen.",
                "$l-ஐத் தட்டினால் அடுத்த திரை திறக்கும்.",
                "$l दबाने से अगली स्क्रीन खुलेगी।",
                "$l ಒತ್ತಿದರೆ ಮುಂದಿನ ಪರದೆ ತೆರೆಯುತ್ತದೆ.",
                "$l నొక్కితే తర్వాతి స్క్రీన్ తెరుచుకుంటుంది.",
                "$l തൊട്ടാൽ അടുത്ത സ്ക്രീൻ തുറക്കും.",
            )
        }
    }
}
