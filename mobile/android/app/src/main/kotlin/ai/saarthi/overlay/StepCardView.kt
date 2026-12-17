package ai.saarthi.overlay

import android.content.Context
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import java.util.Locale

/**
 * Single-language string catalogue shared across native Android Guided Mode overlays & TTS.
 * Never mixes multiple languages on screen at once.
 */
object GuidedStrings {
    /** App languages with their own native strings; anything else is English. */
    val LANGS = listOf("ta", "hi", "kn", "te", "ml")

    fun normalizeLang(language: String?): String {
        if (language == null) return "en"
        return LANGS.firstOrNull { language.startsWith(it, ignoreCase = true) } ?: "en"
    }

    /** Picks the line for [lang] (normalised first). Kannada, Telugu, Malayalam: NEEDS NATIVE REVIEW. */
    fun pick(lang: String, en: String, ta: String, hi: String, kn: String, te: String, ml: String): String =
        when (normalizeLang(lang)) {
            "ta" -> ta
            "hi" -> hi
            "kn" -> kn
            "te" -> te
            "ml" -> ml
            else -> en
        }

    fun localeFor(language: String): Locale = when (val l = normalizeLang(language)) {
        "en" -> Locale("en", "IN")
        else -> Locale(l, "IN")
    }

    fun stepOf(lang: String, index: Int, total: Int): String = pick(
        lang, "Step $index of $total", "படி $index / $total", "चरण $index / $total",
        "ಹಂತ $index / $total", "దశ $index / $total", "ഘട്ടം $index / $total",
    )

    fun languageDisplayName(lang: String): String =
        pick(lang, "English", "தமிழ்", "हिन्दी", "ಕನ್ನಡ", "తెలుగు", "മലയാളം")

    fun guidingStatus(lang: String, index: Int, total: Int): String = pick(
        lang, "Guiding you · $index/$total", "வழிகாட்டுகிறது · $index/$total", "मार्गदर्शन · $index/$total",
        "ಮಾರ್ಗದರ್ಶನ · $index/$total", "మార్గదర్శనం · $index/$total", "വഴികാട്ടുന്നു · $index/$total",
    )

    fun speakingStatus(lang: String): String =
        pick(lang, "Speaking…", "பேசுகிறது…", "बोल रहा है…", "ಮಾತನಾಡುತ್ತಿದೆ…", "మాట్లాడుతోంది…", "സംസാരിക്കുന്നു…")

    fun nextButton(lang: String): String =
        pick(lang, "Next ▸", "அடுத்து ▸", "आगे ▸", "ಮುಂದೆ ▸", "తర్వాత ▸", "അടുത്തത് ▸")

    fun repeatButton(lang: String): String =
        pick(lang, "🔊 Repeat", "🔊 மீண்டும்", "🔊 दोहराएँ", "🔊 ಮತ್ತೆ ಹೇಳಿ", "🔊 మళ్ళీ చెప్పు", "🔊 വീണ്ടും പറയൂ")

    fun moveCardButton(lang: String): String =
        pick(lang, "Move card", "அட்டையை நகர்த்து", "कार्ड खिसकाएँ", "ಕಾರ್ಡ್ ಸರಿಸಿ", "కార్డ్ జరపండి", "കാർഡ് നീക്കുക")

    fun backButton(lang: String): String =
        pick(lang, "↩ Back", "↩ பின்னால்", "↩ वापस", "↩ ಹಿಂದೆ", "↩ వెనక్కి", "↩ പിന്നോട്ട്")

    fun stopButton(lang: String): String =
        pick(lang, "✕ Stop", "✕ நிறுத்து", "✕ रोकें", "✕ ನಿಲ್ಲಿಸಿ", "✕ ఆపండి", "✕ നിർത്തുക")

    fun doneButton(lang: String): String =
        pick(lang, "✓ Done", "✓ முடிந்தது", "✓ हो गया", "✓ ಆಯಿತು", "✓ అయిపోయింది", "✓ കഴിഞ്ഞു")

    fun tapCallout(lang: String, label: String): String = pick(
        lang, "Tap: $label", "தட்டுக: $label", "दबाएँ: $label",
        "ಒತ್ತಿ: $label", "నొక్కండి: $label", "തൊടുക: $label",
    )

    fun scrollDown(lang: String): String = pick(
        lang, "Scroll down a little", "சற்று கீழே உருட்டவும்", "थोड़ा नीचे स्क्रॉल करें",
        "ಸ್ವಲ್ಪ ಕೆಳಗೆ ಸ್ಕ್ರೋಲ್ ಮಾಡಿ", "కొంచెం కిందకు స్క్రోల్ చేయండి", "കുറച്ച് താഴേക്ക് സ്ക്രോൾ ചെയ്യുക",
    )

    fun scrollUp(lang: String): String = pick(
        lang, "Scroll up a little", "சற்று மேலே உருட்டவும்", "थोड़ा ऊपर स्क्रॉल करें",
        "ಸ್ವಲ್ಪ ಮೇಲೆ ಸ್ಕ್ರೋಲ್ ಮಾಡಿ", "కొంచెం పైకి స్క్రోల్ చేయండి", "കുറച്ച് മുകളിലേക്ക് സ്ക്രോൾ ചെയ്യുക",
    )

    fun wrongTap(lang: String): String = pick(
        lang, "That's okay — let's try again", "பரவாயில்லை — மீண்டும் செல்வோம்", "कोई बात नहीं — वापस चलते हैं",
        "ಪರವಾಗಿಲ್ಲ — ಮತ್ತೆ ಪ್ರಯತ್ನಿಸೋಣ", "పర్వాలేదు — మళ్ళీ ప్రయత్నిద్దాం", "സാരമില്ല — വീണ്ടും ശ്രമിക്കാം",
    )

    /** U9: geometry failed validation, so no ring is drawn; the caption still says what to tap. */
    fun cantPointExactly(lang: String): String = pick(
        lang,
        "I can't point to it exactly. Look for it on the screen.",
        "சரியாகக் காட்ட முடியவில்லை. திரையில் இதைத் தேடுங்கள்.",
        "मैं ठीक से नहीं दिखा पा रहा। स्क्रीन पर इसे ढूँढिए।",
        "ನಾನು ಇದನ್ನು ಸರಿಯಾಗಿ ತೋರಿಸಲು ಆಗುತ್ತಿಲ್ಲ. ಪರದೆಯ ಮೇಲೆ ಇದನ್ನು ಹುಡುಕಿ.",
        "నేను దీన్ని సరిగ్గా చూపించలేకపోతున్నాను. స్క్రీన్‌పై దీన్ని వెతకండి.",
        "എനിക്ക് ഇത് കൃത്യമായി കാണിക്കാൻ കഴിയുന്നില്ല. സ്ക്രീനിൽ ഇത് നോക്കൂ.",
    )

    fun targetMissing(lang: String): String = pick(
        lang, "Searching for button on screen…", "பட்டன் தெரியவில்லை — நான் உதவுகிறேன்", "बटन दिख नहीं रहा — मैं मदद करता हूँ",
        "ಬಟನ್ ಕಾಣುತ್ತಿಲ್ಲ — ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ", "బటన్ కనిపించడం లేదు — నేను సహాయం చేస్తాను", "ബട്ടൺ കാണുന്നില്ല — ഞാൻ സഹായിക്കാം",
    )

    fun sensitiveHold(lang: String): String = pick(
        lang,
        "Sensitive screen — please complete this step yourself.",
        "பாதுகாப்பான திரை — இதை நீங்களே செய்யுங்கள்.",
        "संवेदनशील स्क्रीन — कृपया इसे स्वयं पूरा करें।",
        "ಸೂಕ್ಷ್ಮ ಪರದೆ — ದಯವಿಟ್ಟು ಇದನ್ನು ನೀವೇ ಮಾಡಿ.",
        "సున్నితమైన స్క్రీన్ — దయచేసి దీన్ని మీరే చేయండి.",
        "സ്വകാര്യ സ്ക്രീൻ — ദയവായി ഇത് നിങ്ങൾ തന്നെ ചെയ്യൂ.",
    )

    fun defaultDone(lang: String): String = pick(
        lang, "Done! Task completed.", "முடிந்தது! பணி நிறைவடைந்தது.", "हो गया! कार्य पूरा हुआ।",
        "ಆಯಿತು! ಕೆಲಸ ಮುಗಿಯಿತು.", "అయిపోయింది! పని పూర్తయింది.", "കഴിഞ്ഞു! ജോലി പൂർത്തിയായി.",
    )

    fun showAgainButton(lang: String): String = pick(
        lang, "↻ Show again", "↻ மீண்டும் காட்டு", "↻ फिर दिखाएँ",
        "↻ ಮತ್ತೆ ತೋರಿಸಿ", "↻ మళ్ళీ చూపించు", "↻ വീണ്ടും കാണിക്കൂ",
    )

    fun slowerButton(lang: String): String =
        pick(lang, "🐢 Slower", "🐢 மெதுவாக", "🐢 धीरे बोलें", "🐢 ನಿಧಾನವಾಗಿ", "🐢 నెమ్మదిగా", "🐢 പതുക്കെ")

    fun tryYourselfButton(lang: String): String = pick(
        lang, "Try yourself", "நீங்களே முயற்சிக்கவும்", "खुद करके देखें",
        "ನೀವೇ ಪ್ರಯತ್ನಿಸಿ", "మీరే ప్రయత్నించండి", "സ്വയം ശ്രമിക്കൂ",
    )

    fun tryYourselfSpeech(lang: String): String = pick(
        lang,
        "Your turn! Try doing it once yourself — tap Repeat anytime for help.",
        "இப்போது நீங்களே முயற்சியுங்கள்! உதவி தேவைப்பட்டால் Repeat தட்டவும்.",
        "अब खुद करके देखें! मदद चाहिए तो Repeat दबाएँ।",
        "ಈಗ ನೀವೇ ಪ್ರಯತ್ನಿಸಿ! ಸಹಾಯ ಬೇಕಾದರೆ Repeat ಒತ್ತಿ.",
        "ఇప్పుడు మీరే ప్రయత్నించండి! సహాయం కావాలంటే Repeat నొక్కండి.",
        "ഇനി നിങ്ങൾ തന്നെ ശ്രമിക്കൂ! സഹായം വേണമെങ്കിൽ Repeat തൊടൂ.",
    )

    fun recapDoneSummary(lang: String, summary: String): String {
        val clean = summary.trim().takeIf { it.isNotEmpty() } ?: defaultDone(lang)
        return pick(
            lang, "You did it! $clean", "சபாஷ்! $clean", "बहुत बढ़िया! $clean",
            "ಭೇಷ್! $clean", "శభాష్! $clean", "കൊള്ളാം! $clean",
        )
    }

    fun wrongSubScreen(lang: String, header: String?): String {
        val clean = header?.trim()?.takeIf { it.isNotEmpty() }
        return if (clean != null) {
            pick(
                lang,
                "You're on '$clean'. Tap the Back arrow (←) to return.",
                "நீங்கள் '$clean' திரையில் உள்ளீர்கள். திரும்பிச் செல்ல மேலே உள்ள Back (←) பொத்தானைத் தட்டவும்.",
                "आप '$clean' स्क्रीन पर हैं। वापस जाने के लिए ऊपर बाएँ Back (←) दबाएँ।",
                "ನೀವು '$clean' ಪರದೆಯಲ್ಲಿದ್ದೀರಿ. ಹಿಂದೆ ಹೋಗಲು ಮೇಲಿನ Back (←) ಬಟನ್ ಒತ್ತಿ.",
                "మీరు '$clean' స్క్రీన్‌లో ఉన్నారు. వెనక్కి వెళ్ళడానికి పైన ఉన్న Back (←) బటన్ నొక్కండి.",
                "നിങ്ങൾ '$clean' സ്ക്രീനിലാണ്. തിരികെ പോകാൻ മുകളിലെ Back (←) ബട്ടൺ തൊടൂ.",
            )
        } else {
            pick(
                lang,
                "You're on a different screen. Tap the Back arrow (←) to return.",
                "வேறு திரையில் உள்ளீர்கள். திரும்பிச் செல்ல Back (←) பொத்தானைத் தட்டவும்.",
                "आप दूसरी स्क्रीन पर हैं। वापस जाने के लिए Back (←) दबाएँ।",
                "ನೀವು ಬೇರೆ ಪರದೆಯಲ್ಲಿದ್ದೀರಿ. ಹಿಂದೆ ಹೋಗಲು Back (←) ಬಟನ್ ಒತ್ತಿ.",
                "మీరు వేరే స్క్రీన్‌లో ఉన్నారు. వెనక్కి వెళ్ళడానికి Back (←) బటన్ నొక్కండి.",
                "നിങ്ങൾ മറ്റൊരു സ്ക്രീനിലാണ്. തിരികെ പോകാൻ Back (←) ബട്ടൺ തൊടൂ.",
            )
        }
    }

    fun leftTargetApp(lang: String, appName: String): String = pick(
        lang,
        "You left $appName. Tap below to return to $appName.",
        "$appName-ஐ விட்டு வெளியேறிவிட்டீர்கள். மீண்டும் திறக்க கீழே தட்டவும்.",
        "आप $appName से बाहर आ गए हैं। वापस जाने के लिए नीचे दबाएँ।",
        "ನೀವು $appName ಇಂದ ಹೊರಗೆ ಬಂದಿದ್ದೀರಿ. ಮತ್ತೆ ತೆರೆಯಲು ಕೆಳಗೆ ಒತ್ತಿ.",
        "మీరు $appName నుండి బయటకు వచ్చారు. మళ్ళీ తెరవడానికి కింద నొక్కండి.",
        "നിങ്ങൾ $appName-ൽ നിന്ന് പുറത്തുവന്നു. വീണ്ടും തുറക്കാൻ താഴെ തൊടൂ.",
    )

    fun unexpectedDialog(lang: String, dismissLabel: String): String = pick(
        lang,
        "Popup appeared. Tap '$dismissLabel' to close it.",
        "பாப்-அப் வந்துள்ளது. அதை மூட '$dismissLabel'-ஐத் தட்டவும்.",
        "पॉप-अप आया है। इसे बंद करने के लिए '$dismissLabel' दबाएँ।",
        "ಪಾಪ್-ಅಪ್ ಬಂದಿದೆ. ಅದನ್ನು ಮುಚ್ಚಲು '$dismissLabel' ಒತ್ತಿ.",
        "పాప్-అప్ వచ్చింది. దాన్ని మూసేయడానికి '$dismissLabel' నొక్కండి.",
        "ഒരു പോപ്പ്-അപ്പ് വന്നു. അത് അടയ്ക്കാൻ '$dismissLabel' തൊടൂ.",
    )

    fun backtrackedNotice(lang: String, stepCaption: String): String = pick(
        lang,
        "Back on previous screen — let's do: $stepCaption",
        "முந்தைய திரைக்குத் திரும்பியுள்ளோம்: $stepCaption",
        "पिछली स्क्रीन पर वापस आ गए: $stepCaption",
        "ಹಿಂದಿನ ಪರದೆಗೆ ಮರಳಿದ್ದೇವೆ: $stepCaption",
        "మునుపటి స్క్రీన్‌కు తిరిగి వచ్చాం: $stepCaption",
        "മുമ്പത്തെ സ്ക്രീനിലേക്ക് തിരിച്ചെത്തി: $stepCaption",
    )

    /**
     * Guidance Engine v2 messages ([GuidanceSessionController.Msg]) in en / ta / hi / kn / te / ml.
     * [arg] carries the recipe's disabled-hint text or a spoken position cue.
     */
    fun forMsg(lang: String, msg: ai.saarthi.session.GuidanceSessionController.Msg, arg: String? = null): String {
        val l = normalizeLang(lang)
        fun t(en: String, ta: String, hi: String, kn: String, te: String, ml: String) = pick(l, en, ta, hi, kn, te, ml)
        val a = arg.orEmpty()
        return when (msg) {
            ai.saarthi.session.GuidanceSessionController.Msg.LOADING_WAIT -> t(
                "Please wait a moment, it's loading.", "சற்று காத்திருங்கள், ஏற்றப்படுகிறது.", "कृपया थोड़ा रुकिए, लोड हो रहा है।",
                "ದಯವಿಟ್ಟು ಸ್ವಲ್ಪ ಕಾಯಿರಿ, ಲೋಡ್ ಆಗುತ್ತಿದೆ.", "దయచేసి కొంచెం ఆగండి, లోడ్ అవుతోంది.", "ദയവായി അൽപ്പം കാത്തിരിക്കൂ, ലോഡ് ആകുന്നു.")
            ai.saarthi.session.GuidanceSessionController.Msg.DIFFERENT_BUTTON -> t(
                "That's a different button. The one we need is in the yellow box.",
                "அது வேறு பொத்தான். நமக்கு வேண்டியது மஞ்சள் பெட்டியில் உள்ளது.",
                "वह दूसरा बटन है। हमें जो चाहिए वह पीले बॉक्स में है।",
                "ಅದು ಬೇರೆ ಬಟನ್. ನಮಗೆ ಬೇಕಾದದ್ದು ಹಳದಿ ಚೌಕದಲ್ಲಿದೆ.",
                "అది వేరే బటన్. మనకు కావలసింది పసుపు పెట్టెలో ఉంది.",
                "അത് മറ്റൊരു ബട്ടൺ ആണ്. നമുക്ക് വേണ്ടത് മഞ്ഞ ചതുരത്തിലാണ്.")
            ai.saarthi.session.GuidanceSessionController.Msg.DIFFERENT_SWITCH -> t(
                "That's a different switch. Please use the one in the yellow box.",
                "அது வேறு சுவிட்ச். மஞ்சள் பெட்டியில் உள்ளதைப் பயன்படுத்துங்கள்.",
                "वह दूसरा स्विच है। कृपया पीले बॉक्स वाला स्विच इस्तेमाल करें।",
                "ಅದು ಬೇರೆ ಸ್ವಿಚ್. ದಯವಿಟ್ಟು ಹಳದಿ ಚೌಕದಲ್ಲಿರುವುದನ್ನು ಬಳಸಿ.",
                "అది వేరే స్విచ్. దయచేసి పసుపు పెట్టెలో ఉన్నదాన్ని వాడండి.",
                "അത് മറ്റൊരു സ്വിച്ച് ആണ്. ദയവായി മഞ്ഞ ചതുരത്തിലുള്ളത് ഉപയോഗിക്കൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.TAP_INSIDE_BOX -> t(
                "Tap inside the yellow box.", "மஞ்சள் பெட்டிக்குள் தட்டவும்.", "पीले बॉक्स के अंदर दबाएँ।",
                "ಹಳದಿ ಚೌಕದ ಒಳಗೆ ಒತ್ತಿ.", "పసుపు పెట్టె లోపల నొక్కండి.", "മഞ്ഞ ചതുരത്തിനുള്ളിൽ തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.UNEXPECTED_DIALOG -> t(
                "A message popped up. Let's close it: tap the button in the yellow box.",
                "ஒரு செய்தி தோன்றியது. அதை மூடுவோம்: மஞ்சள் பெட்டியில் உள்ள பொத்தானைத் தட்டவும்.",
                "एक संदेश आ गया। इसे बंद करते हैं: पीले बॉक्स वाला बटन दबाएँ।",
                "ಒಂದು ಸಂದೇಶ ಬಂತು. ಅದನ್ನು ಮುಚ್ಚೋಣ: ಹಳದಿ ಚೌಕದಲ್ಲಿರುವ ಬಟನ್ ಒತ್ತಿ.",
                "ఒక సందేశం వచ్చింది. దాన్ని మూసేద్దాం: పసుపు పెట్టెలోని బటన్ నొక్కండి.",
                "ഒരു സന്ദേശം വന്നു. നമുക്ക് അത് അടയ്ക്കാം: മഞ്ഞ ചതുരത്തിലെ ബട്ടൺ തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.TAP_OUTSIDE -> t(
                "Let's close this. Tap outside the box, in the shaded area.",
                "இதை மூடுவோம். பெட்டிக்கு வெளியே, நிழலான பகுதியில் தட்டவும்.",
                "इसे बंद करते हैं। बॉक्स के बाहर, धुंधले हिस्से पर दबाएँ।",
                "ಇದನ್ನು ಮುಚ್ಚೋಣ. ಚೌಕದ ಹೊರಗೆ, ಮಸುಕಾದ ಭಾಗದಲ್ಲಿ ಒತ್ತಿ.",
                "దీన్ని మూసేద్దాం. పెట్టె బయట, నీడగా ఉన్న చోట నొక్కండి.",
                "ഇത് അടയ്ക്കാം. ചതുരത്തിന് പുറത്ത്, മങ്ങിയ ഭാഗത്ത് തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.OFF_APP_PAUSED -> t(
                "I've paused the guide. Tap the Saarthi button when you want to continue.",
                "வழிகாட்டியை நிறுத்தி வைத்துள்ளேன். தொடர Saarthi பொத்தானைத் தட்டவும்.",
                "मैंने गाइड रोक दी है। जारी रखने के लिए Saarthi बटन दबाएँ।",
                "ನಾನು ಮಾರ್ಗದರ್ಶನವನ್ನು ನಿಲ್ಲಿಸಿದ್ದೇನೆ. ಮುಂದುವರಿಸಲು Saarthi ಬಟನ್ ಒತ್ತಿ.",
                "నేను గైడ్‌ను ఆపాను. కొనసాగించడానికి Saarthi బటన్ నొక్కండి.",
                "ഞാൻ ഗൈഡ് നിർത്തിവെച്ചു. തുടരാൻ Saarthi ബട്ടൺ തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.RESUMED -> t(
                "Welcome back. Let's continue.", "மீண்டும் வருக. தொடருவோம்.", "वापसी पर स्वागत है। चलिए जारी रखें।",
                "ಮತ್ತೆ ಸ್ವಾಗತ. ಮುಂದುವರಿಸೋಣ.", "తిరిగి స్వాగతం. కొనసాగిద్దాం.", "തിരികെ സ്വാഗതം. നമുക്ക് തുടരാം.")
            ai.saarthi.session.GuidanceSessionController.Msg.KEYBOARD_HINT -> t(
                "The keyboard opened. You can close it with the Back button or by swiping back.",
                "விசைப்பலகை திறந்தது. Back பொத்தான் அல்லது பின் ஸ்வைப் மூலம் மூடலாம்.",
                "कीबोर्ड खुल गया। आप इसे Back बटन से या पीछे स्वाइप करके बंद कर सकते हैं।",
                "ಕೀಬೋರ್ಡ್ ತೆರೆಯಿತು. Back ಬಟನ್ ಒತ್ತಿ ಅಥವಾ ಹಿಂದಕ್ಕೆ ಸ್ವೈಪ್ ಮಾಡಿ ಅದನ್ನು ಮುಚ್ಚಬಹುದು.",
                "కీబోర్డ్ తెరుచుకుంది. Back బటన్‌తో లేదా వెనక్కి స్వైప్ చేసి దాన్ని మూసేయవచ్చు.",
                "കീബോർഡ് തുറന്നു. Back ബട്ടൺ കൊണ്ടോ പിന്നിലേക്ക് സ്വൈപ്പ് ചെയ്തോ അത് അടയ്ക്കാം.")
            ai.saarthi.session.GuidanceSessionController.Msg.SCROLL_DOWN -> scrollDown(l)
            ai.saarthi.session.GuidanceSessionController.Msg.SCROLL_UP -> scrollUp(l)
            ai.saarthi.session.GuidanceSessionController.Msg.SCROLL_BACK -> t(
                "You went a little too far. Scroll back a little.",
                "கொஞ்சம் அதிகமாகச் சென்றுவிட்டீர்கள். சற்று பின்னோக்கி ஸ்க்ரோல் செய்யுங்கள்.",
                "आप थोड़ा आगे निकल गए। थोड़ा वापस स्क्रॉल करें।",
                "ನೀವು ಸ್ವಲ್ಪ ಹೆಚ್ಚು ಮುಂದೆ ಹೋದಿರಿ. ಸ್ವಲ್ಪ ಹಿಂದಕ್ಕೆ ಸ್ಕ್ರೋಲ್ ಮಾಡಿ.",
                "మీరు కొంచెం ఎక్కువ ముందుకు వెళ్ళారు. కొంచెం వెనక్కి స్క్రోల్ చేయండి.",
                "നിങ്ങൾ കുറച്ച് അധികം മുന്നോട്ട് പോയി. കുറച്ച് പിന്നോട്ട് സ്ക്രോൾ ചെയ്യൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.DISABLED_TARGET -> arg?.takeIf { it.isNotBlank() } ?: t(
                "This button is not ready yet. Something else needs to be done first.",
                "இந்த பொத்தான் இன்னும் தயாராக இல்லை. முதலில் வேறொன்றைச் செய்ய வேண்டும்.",
                "यह बटन अभी तैयार नहीं है। पहले कुछ और करना होगा।",
                "ಈ ಬಟನ್ ಇನ್ನೂ ಸಿದ್ಧವಾಗಿಲ್ಲ. ಮೊದಲು ಬೇರೆ ಏನನ್ನಾದರೂ ಮಾಡಬೇಕು.",
                "ఈ బటన్ ఇంకా సిద్ధంగా లేదు. ముందు వేరే ఏదో చేయాలి.",
                "ഈ ബട്ടൺ ഇനിയും തയ്യാറായിട്ടില്ല. ആദ്യം മറ്റൊന്ന് ചെയ്യണം.")
            ai.saarthi.session.GuidanceSessionController.Msg.POSITION_CUE -> t(
                "It's $a.", "அது $a உள்ளது.", "यह $a है।",
                "ಅದು $a ಇದೆ.", "అది $a ఉంది.", "അത് $a ഉണ്ട്.")
            // U11: the single idle offer.
            ai.saarthi.session.GuidanceSessionController.Msg.IDLE_REPEAT -> t(
                "Take your time. Need help? Tap Help, Repeat or Slower.",
                "நேரம் எடுத்துக்கொள்ளுங்கள். உதவி வேண்டுமா? உதவி, மீண்டும் அல்லது மெதுவாக என்பதைத் தட்டுங்கள்.",
                "आराम से कीजिए। मदद चाहिए? मदद, दोहराएँ या धीरे दबाइए।",
                "ನಿಧಾನವಾಗಿ ಮಾಡಿ. ಸಹಾಯ ಬೇಕೇ? ಸಹಾಯ, ಮತ್ತೆ ಅಥವಾ ನಿಧಾನ ಒತ್ತಿ.",
                "నెమ్మదిగా చేయండి. సహాయం కావాలా? సహాయం, మళ్ళీ లేదా నెమ్మదిగా నొక్కండి.",
                "സമയമെടുത്തോളൂ. സഹായം വേണോ? സഹായം, വീണ്ടും അല്ലെങ്കിൽ പതുക്കെ തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.EXPLAIN_AGAIN -> t(
                "Shall I explain again? Tap Repeat.", "மீண்டும் விளக்கட்டுமா? Repeat-ஐத் தட்டவும்.", "क्या मैं फिर से समझाऊँ? Repeat दबाएँ।",
                "ಮತ್ತೆ ವಿವರಿಸಲೇ? Repeat ಒತ್ತಿ.", "మళ్ళీ వివరించనా? Repeat నొక్కండి.", "വീണ്ടും വിശദീകരിക്കണോ? Repeat തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.RESTART_OFFER -> t(
                "Shall we start again from the beginning?", "தொடக்கத்திலிருந்து மீண்டும் தொடங்கலாமா?", "क्या शुरुआत से फिर से करें?",
                "ಮೊದಲಿನಿಂದ ಮತ್ತೆ ಶುರು ಮಾಡೋಣವೇ?", "మొదటి నుండి మళ్ళీ మొదలుపెడదామా?", "തുടക്കം മുതൽ വീണ്ടും തുടങ്ങട്ടെ?")
            ai.saarthi.session.GuidanceSessionController.Msg.CANT_FIND -> t(
                "I can't find it on this screen. Let's start again from the beginning.",
                "இந்தத் திரையில் அதைக் காணவில்லை. தொடக்கத்திலிருந்து மீண்டும் தொடங்குவோம்.",
                "मुझे यह इस स्क्रीन पर नहीं मिल रहा। चलिए शुरुआत से फिर करते हैं।",
                "ಈ ಪರದೆಯಲ್ಲಿ ಅದು ಸಿಗುತ್ತಿಲ್ಲ. ಮೊದಲಿನಿಂದ ಮತ್ತೆ ಶುರು ಮಾಡೋಣ.",
                "ఈ స్క్రీన్‌లో అది కనిపించడం లేదు. మొదటి నుండి మళ్ళీ మొదలుపెడదాం.",
                "ഈ സ്ക്രീനിൽ അത് കാണുന്നില്ല. തുടക്കം മുതൽ വീണ്ടും തുടങ്ങാം.")
            ai.saarthi.session.GuidanceSessionController.Msg.REROUTE -> t(
                "No problem, we can get there from here too.", "பரவாயில்லை, இங்கிருந்தும் அங்கே செல்லலாம்.", "कोई बात नहीं, यहाँ से भी वहाँ पहुँच सकते हैं।",
                "ಪರವಾಗಿಲ್ಲ, ಇಲ್ಲಿಂದಲೂ ಅಲ್ಲಿಗೆ ಹೋಗಬಹುದು.", "పర్వాలేదు, ఇక్కడి నుండి కూడా అక్కడికి వెళ్ళవచ్చు.", "സാരമില്ല, ഇവിടെ നിന്നും അവിടേക്ക് പോകാം.")
            ai.saarthi.session.GuidanceSessionController.Msg.WRONG_SCREEN_BACK -> t(
                "This screen is different. That's okay. Tap Back in the yellow box to return.",
                "இது வேறு திரை. பரவாயில்லை. திரும்ப மஞ்சள் பெட்டியில் உள்ள Back-ஐத் தட்டவும்.",
                "यह दूसरी स्क्रीन है। कोई बात नहीं। वापस जाने के लिए पीले बॉक्स में Back दबाएँ।",
                "ಇದು ಬೇರೆ ಪರದೆ. ಪರವಾಗಿಲ್ಲ. ಹಿಂದೆ ಹೋಗಲು ಹಳದಿ ಚೌಕದಲ್ಲಿರುವ Back ಒತ್ತಿ.",
                "ఇది వేరే స్క్రీన్. పర్వాలేదు. వెనక్కి వెళ్ళడానికి పసుపు పెట్టెలోని Back నొక్కండి.",
                "ഇത് മറ്റൊരു സ്ക്രീൻ ആണ്. സാരമില്ല. തിരികെ പോകാൻ മഞ്ഞ ചതുരത്തിലെ Back തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.GESTURE_BACK -> t(
                "This screen is different. That's okay. To go back, swipe in from the left edge of the screen, like the arrow shows.",
                "இது வேறு திரை. பரவாயில்லை. பின் செல்ல, அம்புக்குறி காட்டுவது போல திரையின் இடது ஓரத்திலிருந்து உள்ளே ஸ்வைப் செய்யுங்கள்.",
                "यह दूसरी स्क्रीन है। कोई बात नहीं। वापस जाने के लिए तीर की तरह स्क्रीन के बाएँ किनारे से अंदर स्वाइप करें।",
                "ಇದು ಬೇರೆ ಪರದೆ. ಪರವಾಗಿಲ್ಲ. ಹಿಂದೆ ಹೋಗಲು, ಬಾಣ ತೋರಿಸುವಂತೆ ಪರದೆಯ ಎಡ ಅಂಚಿನಿಂದ ಒಳಗೆ ಸ್ವೈಪ್ ಮಾಡಿ.",
                "ఇది వేరే స్క్రీన్. పర్వాలేదు. వెనక్కి వెళ్ళడానికి, బాణం చూపినట్లు స్క్రీన్ ఎడమ అంచు నుండి లోపలికి స్వైప్ చేయండి.",
                "ഇത് മറ്റൊരു സ്ക്രീൻ ആണ്. സാരമില്ല. തിരികെ പോകാൻ, അമ്പടയാളം കാണിക്കുന്നതുപോലെ സ്ക്രീനിന്റെ ഇടത് അരികിൽ നിന്ന് അകത്തേക്ക് സ്വൈപ്പ് ചെയ്യൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.INTERSTITIAL -> t(
                "The app is showing a welcome or update screen. Please finish it, then I'll continue.",
                "செயலி வரவேற்பு அல்லது புதுப்பிப்புத் திரையைக் காட்டுகிறது. அதை முடித்ததும் நான் தொடர்கிறேன்.",
                "ऐप स्वागत या अपडेट स्क्रीन दिखा रहा है। इसे पूरा कर लें, फिर मैं जारी रखूँगा।",
                "ಆಪ್ ಸ್ವಾಗತ ಅಥವಾ ಅಪ್‌ಡೇಟ್ ಪರದೆ ತೋರಿಸುತ್ತಿದೆ. ದಯವಿಟ್ಟು ಅದನ್ನು ಮುಗಿಸಿ, ನಂತರ ನಾನು ಮುಂದುವರಿಸುತ್ತೇನೆ.",
                "యాప్ స్వాగతం లేదా అప్‌డేట్ స్క్రీన్ చూపిస్తోంది. దయచేసి దాన్ని పూర్తి చేయండి, తర్వాత నేను కొనసాగిస్తాను.",
                "ആപ്പ് ഒരു സ്വാഗത അല്ലെങ്കിൽ അപ്ഡേറ്റ് സ്ക്രീൻ കാണിക്കുന്നു. ദയവായി അത് പൂർത്തിയാക്കൂ, എന്നിട്ട് ഞാൻ തുടരാം.")
            ai.saarthi.session.GuidanceSessionController.Msg.SLOW_MODE -> t(
                "Let's go slowly, one thing at a time.", "மெதுவாக, ஒவ்வொன்றாகச் செய்வோம்.", "धीरे-धीरे, एक-एक करके करते हैं।",
                "ನಿಧಾನವಾಗಿ, ಒಂದೊಂದಾಗಿ ಮಾಡೋಣ.", "నెమ్మదిగా, ఒక్కొక్కటిగా చేద్దాం.", "പതുക്കെ, ഓരോന്നായി ചെയ്യാം.")
            ai.saarthi.session.GuidanceSessionController.Msg.OVERFLOW_MENU -> t(
                "It may be in the menu. Tap the three dots at the top right.",
                "அது மெனுவில் இருக்கலாம். மேல் வலதில் உள்ள மூன்று புள்ளிகளைத் தட்டவும்.",
                "यह मेनू में हो सकता है। ऊपर दाईं ओर तीन बिंदु दबाएँ।",
                "ಅದು ಮೆನುವಿನಲ್ಲಿ ಇರಬಹುದು. ಮೇಲೆ ಬಲಭಾಗದಲ್ಲಿರುವ ಮೂರು ಚುಕ್ಕೆಗಳನ್ನು ಒತ್ತಿ.",
                "అది మెనూలో ఉండవచ్చు. పైన కుడివైపు ఉన్న మూడు చుక్కలను నొక్కండి.",
                "അത് മെനുവിൽ ഉണ്ടാകാം. മുകളിൽ വലതുവശത്തെ മൂന്ന് കുത്തുകൾ തൊടൂ.")
            ai.saarthi.session.GuidanceSessionController.Msg.APP_NOT_INSTALLED -> t(
                "This app is not installed on your phone. I have opened the Play Store so you can install it first.",
                "இந்தச் செயலி உங்கள் ஃபோனில் இல்லை. முதலில் நிறுவ Play Store-ஐத் திறந்துள்ளேன்.",
                "यह ऐप आपके फ़ोन में नहीं है। पहले इंस्टॉल करने के लिए मैंने Play Store खोल दिया है।",
                "ಈ ಆಪ್ ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲಿ ಇಲ್ಲ. ಮೊದಲು ಇನ್‌ಸ್ಟಾಲ್ ಮಾಡಲು ನಾನು Play Store ತೆರೆದಿದ್ದೇನೆ.",
                "ఈ యాప్ మీ ఫోన్‌లో లేదు. ముందుగా ఇన్‌స్టాల్ చేయడానికి నేను Play Store తెరిచాను.",
                "ഈ ആപ്പ് നിങ്ങളുടെ ഫോണിൽ ഇല്ല. ആദ്യം ഇൻസ്റ്റാൾ ചെയ്യാൻ ഞാൻ Play Store തുറന്നിട്ടുണ്ട്.")
            ai.saarthi.session.GuidanceSessionController.Msg.APP_VERSION_UNSUPPORTED -> t(
                "Your version of this app ($a) is different from the one I know. Please update the app, then ask me again.",
                "உங்கள் செயலியின் பதிப்பு ($a) எனக்குத் தெரிந்ததிலிருந்து வேறுபட்டது. செயலியைப் புதுப்பித்து மீண்டும் கேளுங்கள்.",
                "आपके ऐप का संस्करण ($a) मेरी जानकारी वाले से अलग है। कृपया ऐप अपडेट करके फिर पूछें।",
                "ನಿಮ್ಮ ಆಪ್ ಆವೃತ್ತಿ ($a) ನನಗೆ ಗೊತ್ತಿರುವುದಕ್ಕಿಂತ ಬೇರೆ. ದಯವಿಟ್ಟು ಆಪ್ ಅಪ್‌ಡೇಟ್ ಮಾಡಿ, ನಂತರ ಮತ್ತೆ ಕೇಳಿ.",
                "మీ యాప్ వెర్షన్ ($a) నాకు తెలిసినదానికంటే వేరుగా ఉంది. దయచేసి యాప్‌ను అప్‌డేట్ చేసి, మళ్ళీ అడగండి.",
                "നിങ്ങളുടെ ആപ്പിന്റെ പതിപ്പ് ($a) എനിക്ക് അറിയാവുന്നതിൽ നിന്ന് വ്യത്യസ്തമാണ്. ദയവായി ആപ്പ് അപ്ഡേറ്റ് ചെയ്ത് വീണ്ടും ചോദിക്കൂ.")
        }
    }

    fun restartChip(lang: String): String = pick(
        lang, "Start again", "மீண்டும் தொடங்கு", "फिर से शुरू करें",
        "ಮತ್ತೆ ಶುರು ಮಾಡಿ", "మళ్ళీ మొదలుపెట్టండి", "വീണ്ടും തുടങ്ങൂ",
    )

    fun continueChip(lang: String): String =
        pick(lang, "Continue", "தொடர்க", "जारी रखें", "ಮುಂದುವರಿಸಿ", "కొనసాగించండి", "തുടരൂ")

    /**
     * Spoken when the user taps the "Go Back" chip. Saarthi is guide-only, so it explains
     * how to go back instead of pressing Back itself.
     */
    fun pressBackHint(lang: String, hasVisibleBack: Boolean): String = if (hasVisibleBack) {
        pick(
            lang,
            "Tap the Back (←) button in the yellow box.",
            "மஞ்சள் பெட்டியில் உள்ள Back (←) பொத்தானைத் தட்டவும்.",
            "पीले बॉक्स में दिखे Back (←) बटन को दबाएँ।",
            "ಹಳದಿ ಚೌಕದಲ್ಲಿರುವ Back (←) ಬಟನ್ ಒತ್ತಿ.",
            "పసుపు పెట్టెలోని Back (←) బటన్ నొక్కండి.",
            "മഞ്ഞ ചതുരത്തിലെ Back (←) ബട്ടൺ തൊടൂ.",
        )
    } else {
        pick(
            lang,
            "Press your phone's Back button, or swipe in from the left edge of the screen.",
            "உங்கள் ஃபோனின் Back பொத்தானை அழுத்தவும், அல்லது திரையின் இடது ஓரத்திலிருந்து உள்ளே ஸ்வைப் செய்யவும்.",
            "अपने फ़ोन का Back बटन दबाएँ, या स्क्रीन के बाएँ किनारे से अंदर की ओर स्वाइप करें।",
            "ನಿಮ್ಮ ಫೋನ್‌ನ Back ಬಟನ್ ಒತ್ತಿ, ಅಥವಾ ಪರದೆಯ ಎಡ ಅಂಚಿನಿಂದ ಒಳಗೆ ಸ್ವೈಪ್ ಮಾಡಿ.",
            "మీ ఫోన్ Back బటన్ నొక్కండి, లేదా స్క్రీన్ ఎడమ అంచు నుండి లోపలికి స్వైప్ చేయండి.",
            "നിങ്ങളുടെ ഫോണിലെ Back ബട്ടൺ അമർത്തൂ, അല്ലെങ്കിൽ സ്ക്രീനിന്റെ ഇടത് അരികിൽ നിന്ന് അകത്തേക്ക് സ്വൈപ്പ് ചെയ്യൂ.",
        )
    }

    fun goBackChip(lang: String): String = pick(
        lang, "← Go Back", "← பின்செல்", "← वापस जाएँ",
        "← ಹಿಂದೆ ಹೋಗಿ", "← వెనక్కి వెళ్ళండి", "← തിരികെ പോകൂ",
    )

    fun returnToAppChip(lang: String, appName: String): String = pick(
        lang, "Open $appName", "$appName திற", "$appName खोलें",
        "$appName ತೆರೆಯಿರಿ", "$appName తెరవండి", "$appName തുറക്കൂ",
    )
}

/**
 * StepCardView — Compact floating Guided Mode bar styled identically to Saarthi's Flutter palette:
 * - Warm Cream surface (SaarthiOverlayTheme.CARD_WARM_SURFACE) + PeachBorder stroke
 * - Crisp Espresso InkDark caption + AmberGlow->Terracotta voice/repeat orb
 * - Prominent Terracotta "Next ▸" pill button + compact PeachSoft Back + muted Stop square
 * - Live status dot ("Speaking…" / "Guiding you · n/m") + language pill + flip "⇅"
 */
class StepCardView(
    context: Context,
    private var onRepeat: () -> Unit,
    private var onBack: () -> Unit,
    private var onStop: () -> Unit,
    private var onNext: (() -> Unit)? = null,
) : LinearLayout(context) {
    // U21b (B-10): light or dark colours, from the phone's mode when the card is created.
    private val oc = OverlayColors.of(context)


    companion object {
        const val MIN_TOUCH_TARGET_DP = 48f
        const val PRIMARY_CTA_MIN_HEIGHT_DP = 56f
        const val CAPTION_TEXT_SIZE_SP = 18f
        const val CAPTION_MAX_LINES = 4
    }

    private val density = resources.displayMetrics.density
    private var activeLanguage = "en"
    private var currentStepIdx = 1
    private var currentStepTotal = 1
    private var isHoldState = false
    private var isCompletionState = false
    private var currentVoiceState: AssistantUiState = AssistantUiState.GUIDING
    private var lastAnnounced = ""

    private val statusDotBg = GradientDrawable().apply {
        shape = GradientDrawable.OVAL
        setColor(SaarthiOverlayTheme.STATUS_SUCCESS)
    }

    private val statusDotView = View(context).apply {
        val size = (8 * density).toInt()
        layoutParams = LayoutParams(size, size).apply {
            marginEnd = (6 * density).toInt()
        }
        background = statusDotBg
    }

    private val statusLabel = TextView(context).apply {
        setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
        setTypeface(Typeface.DEFAULT, Typeface.BOLD)
        setTextColor(oc.inkMuted)
        maxLines = 1
        ellipsize = TextUtils.TruncateAt.END
        layoutParams = LayoutParams(0, LayoutParams.WRAP_CONTENT, 1f)
    }

    private val langBadge = TextView(context).apply {
        setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f)
        setTypeface(Typeface.DEFAULT, Typeface.BOLD)
        setTextColor(oc.primary)
        val hPad = (8 * density).toInt()
        val vPad = (3 * density).toInt()
        setPadding(hPad, vPad, hPad, vPad)
        background = GradientDrawable().apply {
            setColor(oc.tonalBg)
            cornerRadius = 8f * density
        }
        layoutParams = LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT).apply {
            marginStart = (6 * density).toInt()
        }
    }

    private var onFlipPosition: (() -> Unit)? = null
    private var onShowAgain: (() -> Unit)? = null
    private var onSlower: (() -> Unit)? = null
    private var onTryYourself: (() -> Unit)? = null

    private val moveCardButton = TextView(context).apply {
        text = "⇅"
        contentDescription = "Move card"
        setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f)
        setTypeface(Typeface.DEFAULT, Typeface.BOLD)
        setTextColor(oc.primary)
        gravity = Gravity.CENTER
        val size = (MIN_TOUCH_TARGET_DP * density).toInt()
        layoutParams = LayoutParams(size, size).apply {
            marginStart = (6 * density).toInt()
        }
        background = GradientDrawable().apply {
            setColor(oc.tonalBg)
            cornerRadius = 12f * density
        }
        setOnClickListener { onFlipPosition?.invoke() }
    }

    /** U10: "Step n of N" only for fixed plans; live plans can change length. */
    private var stepTotalKnown = true

    /** U10 progress dots (fixed plans of up to [StepPill.MAX_DOTS] steps). */
    private val dotsRow = LinearLayout(context).apply {
        orientation = HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        layoutParams = LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT).apply {
            marginStart = (6 * density).toInt()
        }
    }

    private val captionLabel = TextView(context).apply {
        // U10: speaker icon marks the line that is also spoken.
        setCompoundDrawablesRelativeWithIntrinsicBounds(ai.saarthi.R.drawable.ic_ctrl_speaker, 0, 0, 0)
        compoundDrawablePadding = (8 * density).toInt()
        compoundDrawableTintList = android.content.res.ColorStateList.valueOf(SaarthiTokens.LIGHT.accentInk)
        setTextSize(TypedValue.COMPLEX_UNIT_SP, CAPTION_TEXT_SIZE_SP)
        setTypeface(Typeface.DEFAULT, Typeface.BOLD)
        setTextColor(oc.ink)
        maxLines = CAPTION_MAX_LINES
        ellipsize = TextUtils.TruncateAt.END
        setLineSpacing(2f * density, 1.08f)
    }

    private val whyLabel = TextView(context).apply {
        setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
        setTextColor(oc.inkMuted)
        maxLines = 3
        ellipsize = TextUtils.TruncateAt.END
        visibility = View.GONE
        setPadding(0, 0, 0, (6 * density).toInt())
    }

    private val noticeLabel = TextView(context).apply {
        setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
        setTypeface(Typeface.DEFAULT, Typeface.BOLD)
        setTextColor(oc.noticeInk)
        maxLines = 3
        ellipsize = TextUtils.TruncateAt.END
        visibility = View.GONE
        val hPad = (10 * density).toInt()
        val vPad = (5 * density).toInt()
        setPadding(hPad, vPad, hPad, vPad)
        background = GradientDrawable().apply {
            setColor(oc.noticeBg)
            cornerRadius = 10f * density
            setStroke((1f * density).toInt(), oc.cardBorder)
        }
    }

    private val orbRepeatButton: TextView
    private val backButton: Button
    private val nextButton: Button
    private val stopButton: Button
    private val showAgainButton: Button
    private val slowerButton: Button
    private var cardTapListener: (() -> Unit)? = null

    /** Action buttons row; hidden while the separate controls window (U8, window C) carries them. */
    private var actionRow: LinearLayout? = null
    private var actionsDetached = false
    private var footerRow: LinearLayout? = null

    /**
     * Phase 1b A4/A5. Default: one short instruction only (the controls window shows "2 / 4").
     * [detailExpanded] (after Repeat / Help) adds the reason line and the full hint.
     * [minimized] (after the instruction was spoken) keeps the instruction to one line.
     */
    private var detailExpanded = false
    private var minimized = false
    private var detailText: String? = null
    private var speakerPulse: android.animation.ValueAnimator? = null

    fun setPresentation(expanded: Boolean, minimized: Boolean, detailText: String?) {
        this.detailExpanded = expanded
        this.minimized = minimized && !expanded
        this.detailText = detailText?.takeIf { it.isNotBlank() }
    }

    private val optionsRow = LinearLayout(context).apply {
        orientation = HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        visibility = View.GONE
        layoutParams = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = (8 * density).toInt()
        }
    }

    private val waveformView = VoiceWaveformView(context).apply {
        visibility = View.GONE
        layoutParams = LayoutParams(LayoutParams.MATCH_PARENT, (24 * density).toInt()).apply {
            bottomMargin = (8 * density).toInt()
        }
    }

    init {
        orientation = VERTICAL
        val hPad = (14 * density).toInt()
        val vPad = (12 * density).toInt()
        setPadding(hPad, vPad, hPad, vPad)
        elevation = 14f * density
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_YES
        background = GradientDrawable().apply {
            setColor(oc.cardBg)
            cornerRadius = 20f * density
            setStroke((1.5f * density).toInt(), oc.cardBorder)
        }

        captionLabel.setPadding(0, 0, 0, (6 * density).toInt())
        addView(captionLabel)
        addView(whyLabel)

        val noticeParams = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = (8 * density).toInt()
        }
        addView(noticeLabel, noticeParams)
        addView(waveformView)
        addView(optionsRow)

        val btnRow = LinearLayout(context).apply {
            orientation = HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            layoutParams = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT)
        }

        val orbSize = (MIN_TOUCH_TARGET_DP * density).toInt()
        orbRepeatButton = TextView(context).apply {
            text = "✦"
            contentDescription = "Repeat instruction"
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 19f)
            setTextColor(SaarthiOverlayTheme.WHITE)
            gravity = Gravity.CENTER
            layoutParams = LayoutParams(orbSize, orbSize).apply {
                marginEnd = (8 * density).toInt()
            }
            background = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(
                    SaarthiOverlayTheme.ORB_GRADIENT_START,
                    SaarthiOverlayTheme.ORB_GRADIENT_END,
                ),
            ).apply {
                shape = GradientDrawable.OVAL
                setStroke((1.5f * density).toInt(), SaarthiOverlayTheme.HIGHLIGHT_GOLD)
            }
            setOnClickListener { onRepeat() }
        }

        backButton = makeActionButton(
            "↩",
            oc.tonalBg,
            oc.tonalFg,
            0,
            weight = 0f,
            fixedWidthPx = orbSize,
        ) {
            onBack()
        }.apply {
            (layoutParams as LayoutParams).marginEnd = (8 * density).toInt()
        }

        nextButton = makeActionButton(
            "Next ▸",
            oc.primaryBg,
            oc.primaryFg,
            0,
            weight = 1f,
            minHeightDp = PRIMARY_CTA_MIN_HEIGHT_DP,
        ) {
            onNext?.invoke() ?: onRepeat()
        }

        stopButton = makeActionButton(
            "■",
            SaarthiOverlayTheme.STOP_SURFACE,
            SaarthiOverlayTheme.STOP_INK,
            (8 * density).toInt(),
            weight = 0f,
            fixedWidthPx = orbSize,
        ) {
            onStop()
        }

        showAgainButton = makeActionButton(
            "↻ Show again",
            oc.tonalBg,
            oc.tonalFg,
            0,
            weight = 1f,
        ) {
            onShowAgain?.invoke()
        }.apply {
            visibility = View.GONE
            (layoutParams as LayoutParams).marginEnd = (8 * density).toInt()
        }

        slowerButton = makeActionButton(
            "🐢 Slower",
            oc.tonalBg,
            oc.tonalFg,
            0,
            weight = 1f,
        ) {
            onSlower?.invoke()
        }.apply {
            visibility = View.GONE
        }

        btnRow.addView(orbRepeatButton)
        btnRow.addView(backButton)
        btnRow.addView(nextButton)
        btnRow.addView(showAgainButton)
        btnRow.addView(slowerButton)
        btnRow.addView(stopButton)
        addView(btnRow)
        actionRow = btnRow

        val footer = LinearLayout(context).apply {
            orientation = HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            layoutParams = LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT).apply {
                topMargin = (9 * density).toInt()
            }
        }
        footer.addView(statusDotView)
        footer.addView(statusLabel)
        footer.addView(dotsRow)
        // Phase 1b A4: no language pill on the card (the language lives in Settings).
        langBadge.visibility = View.GONE
        footer.addView(langBadge)
        footer.addView(moveCardButton)
        addView(footer)
        footerRow = footer

        setOnClickListener { cardTapListener?.invoke() }
    }

    private fun makeActionButton(
        label: String,
        bgColor: Int,
        fgColor: Int,
        startMarginPx: Int,
        weight: Float,
        fixedWidthPx: Int = 0,
        minHeightDp: Float = MIN_TOUCH_TARGET_DP,
        onClick: () -> Unit,
    ): Button = Button(context).apply {
        text = label
        contentDescription = label
        isAllCaps = false
        setTextColor(fgColor)
        setSingleLine(true)
        ellipsize = TextUtils.TruncateAt.END
        setAutoSizeTextTypeUniformWithConfiguration(12, 16, 1, TypedValue.COMPLEX_UNIT_SP)
        val btnH = (minHeightDp * density).toInt()
        minHeight = btnH
        minimumHeight = btnH
        minWidth = 0
        minimumWidth = 0
        val hPad = (8 * density).toInt()
        val vPad = (6 * density).toInt()
        setPadding(hPad, vPad, hPad, vPad)
        layoutParams = if (weight > 0f) {
            LayoutParams(0, LayoutParams.WRAP_CONTENT, weight)
        } else {
            LayoutParams(fixedWidthPx.coerceAtLeast(btnH), LayoutParams.WRAP_CONTENT)
        }.apply {
            marginStart = startMarginPx
        }
        background = GradientDrawable().apply {
            setColor(bgColor)
            cornerRadius = 14f * density
        }
        setOnClickListener { onClick() }
    }

    fun updateCallbacks(
        onRepeat: () -> Unit,
        onBack: () -> Unit,
        onStop: () -> Unit,
        onNext: (() -> Unit)? = null,
        onCardTap: (() -> Unit)? = null,
        onFlipCard: (() -> Unit)? = null,
        onShowAgain: (() -> Unit)? = null,
        onSlower: (() -> Unit)? = null,
        onTryYourself: (() -> Unit)? = null,
    ) {
        this.onRepeat = onRepeat
        this.onBack = onBack
        this.onStop = onStop
        this.onNext = onNext
        this.cardTapListener = onCardTap
        this.onFlipPosition = onFlipCard
        this.onShowAgain = onShowAgain
        this.onSlower = onSlower
        this.onTryYourself = onTryYourself
        moveCardButton.visibility = if (onFlipCard != null && !actionsDetached) View.VISIBLE else View.GONE
        isClickable = onCardTap != null && !actionsDetached
    }

    /**
     * U8: when detached the card is a non-touchable callout only. Its buttons, the move button and
     * tap-to-repeat are hidden, because the controls window provides Repeat / Stop.
     */
    fun setStepTotalKnown(known: Boolean) {
        stepTotalKnown = known
    }

    private fun refreshDots() {
        val dots = if (isCompletionState) emptyList() else StepPill.dots(currentStepIdx, currentStepTotal, stepTotalKnown)
        dotsRow.removeAllViews()
        dotsRow.visibility = if (dots.isEmpty()) View.GONE else View.VISIBLE
        val palette = SaarthiTokens.LIGHT
        dots.forEach { d ->
            val size = ((if (d == StepPill.Dot.CURRENT) 10 else 7) * density).toInt()
            dotsRow.addView(View(context).apply {
                layoutParams = LayoutParams(size, size).apply { marginStart = (4 * density).toInt() }
                background = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    when (d) {
                        StepPill.Dot.DONE -> setColor(palette.success)
                        StepPill.Dot.CURRENT -> setColor(palette.accentInk)
                        StepPill.Dot.TODO -> {
                            setColor(palette.surface)
                            setStroke((1.5f * density).toInt().coerceAtLeast(1), palette.outline)
                        }
                    }
                }
            })
        }
    }

    fun setActionsDetached(detached: Boolean) {
        actionsDetached = detached
        actionRow?.visibility = if (detached) View.GONE else View.VISIBLE
        if (detached) moveCardButton.visibility = View.GONE
        isClickable = !detached && cardTapListener != null
    }

    /**
     * Phase 1b A4: speaking is shown by the speaker icon beside the instruction pulsing slowly
     * (under 2 Hz), not by "Speaking…" text. Static when animations are reduced.
     */
    private fun refreshSpeakerPulse() {
        val icon = captionLabel.compoundDrawablesRelative.firstOrNull()?.mutate() ?: return
        val animate = currentVoiceState == AssistantUiState.SPEAKING &&
            !ai.saarthi.resolve.GuidanceConfig.reducedMotion && !isCompletionState
        if (!animate) {
            speakerPulse?.cancel()
            speakerPulse = null
            icon.alpha = 255
            return
        }
        if (speakerPulse != null) return
        speakerPulse = android.animation.ValueAnimator.ofInt(90, 255).apply {
            duration = 600L
            repeatMode = android.animation.ValueAnimator.REVERSE
            repeatCount = android.animation.ValueAnimator.INFINITE
            addUpdateListener { icon.alpha = it.animatedValue as Int }
            start()
        }
    }

    override fun onDetachedFromWindow() {
        speakerPulse?.cancel()
        speakerPulse = null
        super.onDetachedFromWindow()
    }

    fun setVoiceUiState(state: AssistantUiState, rmsLevel: Float = 0f) {
        currentVoiceState = state
        refreshFooterStatus()
        refreshSpeakerPulse()
        if (!state.showsWaveform || state == AssistantUiState.SPEAKING) {
            waveformView.setMode(VoiceWaveformView.Mode.IDLE)
            waveformView.visibility = View.GONE
            return
        }
        waveformView.visibility = View.VISIBLE
        val mode = when (state) {
            AssistantUiState.LISTENING -> VoiceWaveformView.Mode.LISTENING
            AssistantUiState.THINKING -> VoiceWaveformView.Mode.THINKING
            AssistantUiState.SPEAKING -> VoiceWaveformView.Mode.SPEAKING
            else -> VoiceWaveformView.Mode.IDLE
        }
        waveformView.setMode(mode)
        waveformView.setLevel(rmsLevel)
    }

    fun bindOptions(options: List<String>, onSelect: ((String) -> Unit)?) {
        optionsRow.removeAllViews()
        val trimmed = options.map { it.trim() }.filter { it.isNotEmpty() }.take(3)
        if (trimmed.isEmpty() || onSelect == null) {
            optionsRow.visibility = View.GONE
            return
        }
        optionsRow.visibility = View.VISIBLE
        trimmed.forEachIndexed { idx, label ->
            val margin = if (idx == 0) 0 else (8 * density).toInt()
            val btn = makeActionButton(
                label,
                SaarthiOverlayTheme.HIGHLIGHT_GOLD,
                SaarthiOverlayTheme.INK_DARK,
                margin,
                weight = 1f,
            ) {
                onSelect(label)
            }
            optionsRow.addView(btn)
        }
    }

    fun bind(
        stepIndex: Int,
        stepTotal: Int,
        captionText: String,
        language: String = activeLanguage,
        noticeText: String? = null,
        isHold: Boolean = false,
        isCompletion: Boolean = false,
        whyText: String? = null,
        targetNorm: List<Float>? = null,
    ) {
        activeLanguage = GuidedStrings.normalizeLang(language)
        moveCardButton.contentDescription = GuidedStrings.moveCardButton(activeLanguage)
        currentStepIdx = stepIndex.coerceAtLeast(1)
        currentStepTotal = stepTotal.coerceAtLeast(1)
        isHoldState = isHold
        isCompletionState = isCompletion

        langBadge.text = GuidedStrings.languageDisplayName(activeLanguage)
        captionLabel.text = if (isCompletion) captionText else CalloutText.shorten(captionText)
        captionLabel.contentDescription = captionText
        captionLabel.maxLines = if (minimized && !isCompletion && !isHold) 1 else CAPTION_MAX_LINES
        SaarthiFonts.apply(captionLabel, bold = true)
        // Phase 1b A4: the step indicator lives in the controls window while it is shown.
        footerRow?.visibility = if (actionsDetached && !isCompletion && !isHold) View.GONE else View.VISIBLE
        if (!isCompletion && !whyText.isNullOrBlank() && (detailExpanded || !actionsDetached)) {
            whyLabel.text = whyText
            SaarthiFonts.apply(whyLabel, bold = false)
            whyLabel.visibility = View.VISIBLE
        } else {
            whyLabel.visibility = View.GONE
        }

        if (isCompletion) {
            noticeLabel.visibility = View.GONE
            orbRepeatButton.visibility = View.GONE
            backButton.visibility = View.GONE
            nextButton.visibility = View.GONE
            if (onShowAgain != null) {
                showAgainButton.text = GuidedStrings.showAgainButton(activeLanguage)
                showAgainButton.contentDescription = showAgainButton.text
                showAgainButton.visibility = View.VISIBLE
            } else {
                showAgainButton.visibility = View.GONE
            }
            if (onSlower != null) {
                slowerButton.text = GuidedStrings.slowerButton(activeLanguage)
                slowerButton.contentDescription = slowerButton.text
                slowerButton.visibility = View.VISIBLE
            } else {
                slowerButton.visibility = View.GONE
            }
            stopButton.visibility = View.VISIBLE
            stopButton.text = "✓"
            stopButton.setTextColor(SaarthiOverlayTheme.WHITE)
            stopButton.contentDescription = GuidedStrings.doneButton(activeLanguage)
            (stopButton.background as? GradientDrawable)?.setColor(SaarthiOverlayTheme.STATUS_SUCCESS)
            refreshFooterStatus()
            announceIfTalkBackChanged(captionText)
            val recapPractice = onTryYourself
            if (recapPractice != null) {
                bindOptions(listOf(GuidedStrings.tryYourselfButton(activeLanguage))) {
                    recapPractice()
                }
            }
            return
        }

        showAgainButton.visibility = View.GONE
        slowerButton.visibility = View.GONE

        // Recovery / gesture notices always show; the teaching hint only once expanded.
        val shownNotice = noticeText?.takeIf { it.isNotBlank() } ?: detailText?.takeIf { detailExpanded }
        if (!shownNotice.isNullOrBlank()) {
            noticeLabel.text = shownNotice
            SaarthiFonts.apply(noticeLabel, bold = true)
            noticeLabel.visibility = View.VISIBLE
        } else {
            noticeLabel.visibility = View.GONE
        }

        orbRepeatButton.visibility = View.VISIBLE
        orbRepeatButton.contentDescription = GuidedStrings.repeatButton(activeLanguage)

        val canGoBack = stepIndex > 1 && !isHold
        backButton.visibility = if (canGoBack) View.VISIBLE else View.GONE
        backButton.isEnabled = canGoBack
        backButton.contentDescription = GuidedStrings.backButton(activeLanguage)

        val hasNextHandler = onNext != null && !isHold
        // B-01 / U11: no manual Next. Only verified evidence moves to the next step.
        nextButton.visibility = View.GONE
        nextButton.isEnabled = hasNextHandler
        nextButton.alpha = if (hasNextHandler) 1f else 0.55f
        nextButton.text = if (stepIndex >= stepTotal) {
            GuidedStrings.doneButton(activeLanguage)
        } else {
            GuidedStrings.nextButton(activeLanguage)
        }
        nextButton.contentDescription = nextButton.text

        stopButton.visibility = View.VISIBLE
        stopButton.text = "■"
        stopButton.setTextColor(SaarthiOverlayTheme.STOP_INK)
        stopButton.contentDescription = GuidedStrings.stopButton(activeLanguage)
        (stopButton.background as? GradientDrawable)?.setColor(SaarthiOverlayTheme.STOP_SURFACE)

        refreshFooterStatus()

        val stepPrefix = StepPill.label(activeLanguage, currentStepIdx, currentStepTotal, stepTotalKnown)
        // U19c: TalkBack also hears where the target is (the spotlight is hidden from TalkBack).
        announceIfTalkBackChanged(TalkBackCue.stepAnnouncement(stepPrefix, captionText, noticeText, targetNorm, activeLanguage))
    }

    private fun refreshFooterStatus() {
        when {
            isCompletionState -> {
                statusDotBg.setColor(SaarthiOverlayTheme.STATUS_SUCCESS)
                statusLabel.text = GuidedStrings.doneButton(activeLanguage)
            }
            isHoldState -> {
                statusDotBg.setColor(SaarthiOverlayTheme.STATUS_HOLD)
                statusLabel.text = StepPill.label(activeLanguage, currentStepIdx, currentStepTotal, stepTotalKnown)
            }
            currentVoiceState == AssistantUiState.SPEAKING -> {
                // Phase 1b A4: no "Speaking…" text; the speaker icon pulses instead.
                statusDotBg.setColor(SaarthiOverlayTheme.STATUS_SPEAKING)
                statusLabel.text = StepPill.label(activeLanguage, currentStepIdx, currentStepTotal, stepTotalKnown)
            }
            else -> {
                statusDotBg.setColor(SaarthiOverlayTheme.STATUS_SUCCESS)
                statusLabel.text = StepPill.label(activeLanguage, currentStepIdx, currentStepTotal, stepTotalKnown)
            }
        }
        refreshDots()
    }

    private fun announceIfTalkBackChanged(announcement: String) {
        if (announcement == lastAnnounced) return
        lastAnnounced = announcement
        val am = context.getSystemService(Context.ACCESSIBILITY_SERVICE) as? AccessibilityManager
        if (am?.isEnabled == true && am.isTouchExplorationEnabled) {
            @Suppress("DEPRECATION")
            announceForAccessibility(announcement)
        }
    }
}
