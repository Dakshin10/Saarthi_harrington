package ai.saarthi.action.core

/** What is said when a run ended because Saarthi's server could not be reached. */
object ConnectionWords {
    /** The codes of [ActionRunCore.onLinkFailure], and no answer in time. */
    fun isConnection(reasonCode: String): Boolean = reasonCode.startsWith("link_") || reasonCode == "server_timeout"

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
