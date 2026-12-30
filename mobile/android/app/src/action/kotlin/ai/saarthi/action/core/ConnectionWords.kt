package ai.saarthi.action.core

/** What is said when a run ended because Saarthi's server could not be reached. */
object ConnectionWords {
    /** The codes of [ActionRunCore.onLinkFailure], and no answer in time. */
    fun isConnection(reasonCode: String): Boolean = reasonCode.startsWith("link_") || reasonCode == "server_timeout"

    /** Only a call that got no answer at all may be the internet. A server that refused is not. */
    fun lines(reasonCode: String): Map<String, String> = if (reasonCode == "link_network") LOST else HELPER

    // NEEDS NATIVE REVIEW: every line except English.
    val HELPER = mapOf(
        "en" to "My online helper is not working right now, so I stopped. Please ask me again in a little while.",
        "ta" to "என் ஆன்லைன் உதவி இப்போது வேலை செய்யவில்லை, அதனால் நிறுத்திவிட்டேன். கொஞ்ச நேரம் கழித்து மீண்டும் கேளுங்கள்.",
        "ta_mixed" to "En online helper ippo velai seiyala, adhanaala niruthitten. Konja neram kazhichu thirumba kelunga.",
        "hi" to "मेरा ऑनलाइन सहायक अभी काम नहीं कर रहा, इसलिए मैं रुक गया। कृपया थोड़ी देर बाद फिर से पूछें।",
        "kn" to "ನನ್ನ ಆನ್‌ಲೈನ್ ಸಹಾಯಕ ಈಗ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ, ಅದಕ್ಕೆ ನಿಲ್ಲಿಸಿದೆ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಕೇಳಿ.",
        "te" to "నా ఆన్‌లైన్ సహాయకం ఇప్పుడు పనిచేయడం లేదు, అందుకే ఆపేశాను. కొంచెం సేపటి తర్వాత మళ్ళీ అడగండి.",
        "ml" to "എന്റെ ഓൺലൈൻ സഹായി ഇപ്പോൾ പ്രവർത്തിക്കുന്നില്ല, അതുകൊണ്ട് നിർത്തി. കുറച്ചു കഴിഞ്ഞ് വീണ്ടും ചോദിക്കൂ.",
    )

    // NEEDS NATIVE REVIEW: every line except English.
    val LOST = mapOf(
        "en" to "I lost the connection, so I stopped. Please check the internet and ask me again.",
        "ta" to "இணைப்பு துண்டிக்கப்பட்டது, அதனால் நிறுத்திவிட்டேன். இன்டர்நெட்டைச் சரிபார்த்து மீண்டும் கேளுங்கள்.",
        "ta_mixed" to "Connection cut aayiduchu, adhanaala niruthitten. Internet check panni thirumba kelunga.",
        "hi" to "कनेक्शन टूट गया, इसलिए मैं रुक गया। कृपया इंटरनेट देखें और फिर से पूछें।",
        "kn" to "ಸಂಪರ್ಕ ಕಡಿತವಾಯಿತು, ಅದಕ್ಕೆ ನಿಲ್ಲಿಸಿದೆ. ಇಂಟರ್ನೆಟ್ ನೋಡಿ ಮತ್ತೆ ಕೇಳಿ.",
        "te" to "కనెక్షన్ తెగిపోయింది, అందుకే ఆపేశాను. ఇంటర్నెట్ చూసి మళ్ళీ అడగండి.",
        "ml" to "കണക്ഷൻ പോയി, അതുകൊണ്ട് നിർത്തി. ഇന്റർനെറ്റ് നോക്കി വീണ്ടും ചോദിക്കൂ.",
    )
}
