package ai.saarthi.safety

import ai.saarthi.companion.scam.CallSignal
import ai.saarthi.screen.ScreenNormalizer
import android.content.Context

/**
 * Scam guard: pauses guidance if a phone call is active while the user opens a
 * payment/banking or remote-access app, or when pasted/shared/visible screen text
 * exhibits high-confidence EN/TA/HI/KN/TE/ML scam markers. Never reads raw SMS or notifications.
 */
object ScamGuard {

    data class ScamAlert(
        val triggered: Boolean,
        val reason: String? = null,
        val speechText: String = "",
        val captionText: String = "",
        val continueLabel: String = "Continue",
        val stopLabel: String = "Stop",
    )

    private val digitalArrestRegex = Regex(
        """digital\s+arrest|cyber\s*(?:crime|police).{0,25}arrest|(?:cbi|police|court|customs).{0,35}(?:warrant|skype|video\s*call|stay\s+on\s+call)|டிஜிட்டல்\s*கைது|डिजिटल\s*अरेस्ट|सुप्रीम\s*कोर्ट\s*वारंट|ಡಿಜಿಟಲ್\s*ಅರೆಸ್ಟ್|ಡಿಜಿಟಲ್\s*ಬಂಧನ|డిజిటల్\s*అరెస్ట్|డిజిటల్\s*అరెస్టు|ഡിജിറ്റൽ\s*അറസ്റ്റ്""",
        RegexOption.IGNORE_CASE,
    )
    private val fakeKycRegex = Regex(
        """(?:kyc|sim|bank\s*account|account).{0,35}(?:expired|blocked|suspended|deactivat|update\s+immediately)|(?:கேஒய்சி|வங்கி).{0,35}(?:முடக்க|புதுப்பிக்க)|(?:केवाईसी|बैंक\s*खाता).{0,35}(?:बंद|ब्लॉक|अपडेट)|(?:ಕೆವೈಸಿ|ಬ್ಯಾಂಕ್\s*ಖಾತೆ).{0,35}(?:ಬ್ಲಾಕ್|ಸ್ಥಗಿತ|ಅಪ್‌ಡೇಟ್|ಬಂದ್)|(?:కేవైసీ|బ్యాంక్\s*ఖాతా).{0,35}(?:బ్లాక్|నిలిపి|అప్‌డేట్)|(?:കെവൈസി|ബാങ്ക്\s*അക്കൗണ്ട്).{0,35}(?:ബ്ലോക്ക്|മരവിപ്പി|അപ്ഡേറ്റ്)""",
        RegexOption.IGNORE_CASE,
    )
    private val apkOrOtpRegex = Regex(
        """\.apk\b|(?:download|install).{0,20}\b(?:apk|anydesk|teamviewer|quicksupport)\b|(?:share|send|tell|give)\s+(?:your\s+)?otp\b|scan\s+qr\s+to\s+(?:receive|get)\s+(?:money|cash|refund)|(?:ஏபிகே|ஓடிபி).{0,25}(?:பதிவிறக்க|பகிர)|(?:\.apk|एपीके|ओटीपी|otp).{0,25}(?:डाउनलोड|बताएं|भेजें)|(?:ಎಪಿಕೆ|ಒಟಿಪಿ|ಓಟಿಪಿ|otp).{0,25}(?:ಡೌನ್‌ಲೋಡ್|ಹೇಳಿ|ಕಳುಹಿಸಿ|ಕಳಿಸಿ)|(?:ఏపీకే|ఓటీపీ|otp).{0,25}(?:డౌన్‌లోడ్|చెప్పండి|పంపండి)|(?:എപികെ|ഒടിപി|otp).{0,25}(?:ഡൗൺലോഡ്|പറയൂ|അയക്കൂ|അയയ്ക്കൂ)""",
        RegexOption.IGNORE_CASE,
    )
    private val lotteryPrizeRegex = Regex(
        """(?:won|winner|congratulations).{0,35}(?:lottery|prize|lakh|crore|reward)|(?:claim|pay|fee).{0,25}(?:lottery|prize|reward)|(?:பரிசு|லாட்டரி).{0,25}(?:வென்று|கட்டணம்)|(?:लॉटरी|इनाम).{0,25}(?:जीती|जीते|फीस)|(?:ಲಾಟರಿ|ಬಹುಮಾನ).{0,25}(?:ಗೆದ್ದ|ಶುಲ್ಕ)|(?:లాటరీ|బహుమతి).{0,25}(?:గెలుచు|గెలిచా|రుసుము|ఫీజు)|(?:ലോട്ടറി|സമ്മാനം).{0,25}(?:നേടി|ഫീസ്)""",
        RegexOption.IGNORE_CASE,
    )

    /**
     * Permission-free: audio mode IN_CALL (SIM) or IN_COMMUNICATION (WhatsApp and other VoIP).
     * Before 2026-12-10 this returned false unless READ_PHONE_STATE was granted, which nothing
     * requested, so the call-plus-payment-app guard never fired.
     */
    fun isCallActive(context: Context): Boolean = CallSignal.forContext(context).isCallActive()

    fun evaluate(
        packageName: String,
        callActive: Boolean,
        language: String = "en",
        paymentPackages: Set<String> = SafetyConfigCache.sensitivePackages,
        remoteAccessPackages: Set<String> = SafetyConfigCache.remoteAccessPackages,
    ): ScamAlert {
        if (!callActive) return ScamAlert(triggered = false)
        val reason = when (packageName) {
            in remoteAccessPackages -> "call_with_remote_access"
            in paymentPackages -> "call_with_payment_app"
            else -> return ScamAlert(triggered = false)
        }
        return ScamAlert(
            triggered = true,
            reason = reason,
            speechText = speechForLanguage(language),
            captionText = captionForLanguage(language),
            continueLabel = when (language.lowercase()) {
                "ta", "ta_mixed" -> "தொடர்"
                "hi" -> "जारी रखें"
                "kn" -> "ಮುಂದುವರಿಸಿ"
                "te" -> "కొనసాగించు"
                "ml" -> "തുടരുക"
                else -> "Continue"
            },
            stopLabel = when (language.lowercase()) {
                "ta", "ta_mixed" -> "நிறுத்து"
                "hi" -> "रोकें"
                "kn" -> "ನಿಲ್ಲಿಸಿ"
                "te" -> "ఆపు"
                "ml" -> "നിർത്തുക"
                else -> "Stop"
            },
        )
    }

    private fun speechForLanguage(language: String): String = when (language.lowercase()) {
        "ta", "ta_mixed" -> "Phone-la yaaravadhu idha seiya solraangala? Bank eppavum PIN kekkaadhu."
        "hi" -> "क्या फ़ोन पर कोई आपसे यह करने को कह रहा है? बैंक कभी आपका पिन नहीं माँगते।"
        "kn" -> "ಫೋನ್‌ನಲ್ಲಿ ಯಾರಾದರೂ ಇದನ್ನು ಮಾಡಲು ಹೇಳುತ್ತಿದ್ದಾರೆಯೇ? ಬ್ಯಾಂಕ್ ಎಂದಿಗೂ ನಿಮ್ಮ ಪಿನ್ ಕೇಳುವುದಿಲ್ಲ."
        "te" -> "ఫోన్‌లో ఎవరైనా దీన్ని చేయమని చెబుతున్నారా? బ్యాంక్ ఎప్పుడూ మీ పిన్ అడగదు."
        "ml" -> "ഫോണിൽ ആരെങ്കിലും ഇത് ചെയ്യാൻ പറയുന്നുണ്ടോ? ബാങ്ക് ഒരിക്കലും നിങ്ങളുടെ പിൻ ചോദിക്കില്ല."
        else -> "Is someone on the phone asking you to do this? Banks never ask for your PIN."
    }

    private fun captionForLanguage(language: String): String = when (language.lowercase()) {
        "ta", "ta_mixed" -> "வங்கி ஒருபோதும் PIN கேட்காது. கவனமாக இருங்கள்."
        "hi" -> "बैंक कभी आपका PIN नहीं माँगते। सावधान रहें।"
        "kn" -> "ಬ್ಯಾಂಕ್ ಎಂದಿಗೂ PIN ಕೇಳುವುದಿಲ್ಲ. ಎಚ್ಚರವಾಗಿರಿ."
        "te" -> "బ్యాంక్ ఎప్పుడూ PIN అడగదు. జాగ్రత్తగా ఉండండి."
        "ml" -> "ബാങ്ക് ഒരിക്കലും PIN ചോദിക്കില്ല. ശ്രദ്ധിക്കൂ."
        else -> "Banks never ask for your PIN."
    }

    fun assessText(text: String, language: String = "en"): ScamAlert {
        val cleaned = text.trim()
        if (cleaned.isEmpty()) return ScamAlert(triggered = false)
        val reason = when {
            digitalArrestRegex.containsMatchIn(cleaned) -> "scam_digital_arrest"
            fakeKycRegex.containsMatchIn(cleaned) -> "scam_fake_kyc"
            apkOrOtpRegex.containsMatchIn(cleaned) -> "scam_apk_or_otp"
            lotteryPrizeRegex.containsMatchIn(cleaned) -> "scam_lottery_prize"
            else -> return ScamAlert(triggered = false)
        }
        return ScamAlert(
            triggered = true,
            reason = reason,
            speechText = textScamSpeech(language),
            captionText = textScamCaption(language),
            continueLabel = when (language.lowercase()) {
                "ta", "ta_mixed" -> "தொடர்"
                "hi" -> "जारी रखें"
                "kn" -> "ಮುಂದುವರಿಸಿ"
                "te" -> "కొనసాగించు"
                "ml" -> "തുടരുക"
                else -> "Continue"
            },
            stopLabel = when (language.lowercase()) {
                "ta", "ta_mixed" -> "நிறுத்து"
                "hi" -> "रोकें"
                "kn" -> "ನಿಲ್ಲಿಸಿ"
                "te" -> "ఆపు"
                "ml" -> "നിർത്തുക"
                else -> "Stop"
            },
        )
    }

    fun assessVisibleNodes(
        nodes: List<ScreenNormalizer.RawNode>,
        language: String = "en",
    ): ScamAlert {
        if (nodes.isEmpty()) return ScamAlert(triggered = false)
        val joined = nodes.asSequence()
            .filter { it.visible }
            .mapNotNull { it.text?.trim()?.takeIf(String::isNotEmpty) ?: it.desc?.trim()?.takeIf(String::isNotEmpty) }
            .take(40)
            .joinToString(" | ")
        return assessText(joined, language)
    }

    private fun textScamSpeech(language: String): String = when (language.lowercase()) {
        "ta", "ta_mixed" -> "Idhu scam pola theriyudhu. Panam anuppadheenga, APK app poadadheenga."
        "hi" -> "यह स्कैम लग रहा है। पैसे न भेजें और अनजान ऐप या OTP साझा न करें।"
        "kn" -> "ಇದು ಮೋಸದಂತೆ ಕಾಣುತ್ತಿದೆ. ಹಣ ಕಳಿಸಬೇಡಿ, ಗೊತ್ತಿಲ್ಲದ ಆಪ್ ಹಾಕಬೇಡಿ, OTP ಹೇಳಬೇಡಿ."
        "te" -> "ఇది మోసంలా ఉంది. డబ్బు పంపకండి, తెలియని యాప్ వేయకండి, OTP చెప్పకండి."
        "ml" -> "ഇത് തട്ടിപ്പ് പോലെ തോന്നുന്നു. പണം അയക്കരുത്, അറിയാത്ത ആപ്പ് ഇടരുത്, OTP പറയരുത്."
        else -> "This looks like a scam. Do not pay, install APKs, or share your OTP."
    }

    private fun textScamCaption(language: String): String = when (language.lowercase()) {
        "ta", "ta_mixed" -> "எச்சரிக்கை: இது மோசடியாக இருக்கலாம். பணம், APK அல்லது OTP பகிராதீர்கள்."
        "hi" -> "सावधान: यह धोखाधड़ी हो सकती है। पैसे, APK या OTP साझा न करें।"
        "kn" -> "ಎಚ್ಚರಿಕೆ: ಇದು ಮೋಸ ಆಗಿರಬಹುದು. ಹಣ, APK ಅಥವಾ OTP ಹಂಚಿಕೊಳ್ಳಬೇಡಿ."
        "te" -> "హెచ్చరిక: ఇది మోసం కావచ్చు. డబ్బు, APK లేదా OTP పంచుకోకండి."
        "ml" -> "മുന്നറിയിപ്പ്: ഇത് തട്ടിപ്പ് ആകാം. പണം, APK അല്ലെങ്കിൽ OTP പങ്കിടരുത്."
        else -> "Scam warning: Do not pay, install APK links, or share OTPs. Ask a trusted family member."
    }
}
