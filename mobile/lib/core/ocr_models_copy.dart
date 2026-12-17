import 'app_language.dart';

/// EN / TA / HI / KN / TE / ML copy for on-device PP-OCRv5 model management (P11).
/// Non-English translations carry `// NEEDS NATIVE REVIEW`.
class OcrModelsCopy {
  const OcrModelsCopy._();

  static String title(AppLanguage lang) => pickLang(
        lang,
        en: 'On-device screen reading models',
        ta: 'சாதனத்திலேயே திரை வாசிப்பு மாதிரிகள்', // NEEDS NATIVE REVIEW
        hi: 'फ़ोन पर ही स्क्रीन पढ़ने के मॉडल', // NEEDS NATIVE REVIEW
        kn: 'ಫೋನ್‌ನಲ್ಲೇ ಸ್ಕ್ರೀನ್ ಓದುವ ಮಾಡೆಲ್‌ಗಳು', // NEEDS NATIVE REVIEW
        te: 'ఫోన్‌లోనే స్క్రీన్ చదివే మోడల్స్', // NEEDS NATIVE REVIEW
        ml: 'ഫോണിൽ തന്നെ സ്ക്രീൻ വായിക്കുന്ന മോഡലുകൾ', // NEEDS NATIVE REVIEW
      );

  static String prompt(AppLanguage lang) => pickLang(
        lang,
        en: 'Optional offline text reading (~10–15 MB per language). Choose Wi-Fi-only or any connection. Your screen never leaves your phone.',
        ta: 'விருப்பமான ஆஃப்லைன் உரை வாசிப்பு (ஒரு மொழிக்கு சுமார் 10–15 MB). வை-ஃபை மட்டும் அல்லது எந்த இணைப்பையும் தேர்ந்தெடுக்கலாம். உங்கள் திரை உங்கள் ஃபோனை விட்டு வெளியேறாது.', // NEEDS NATIVE REVIEW
        hi: 'वैकल्पिक ऑफ़लाइन टेक्स्ट रीडिंग (लगभग 10–15 MB प्रति भाषा)। केवल वाई-फ़ाई या कोई भी कनेक्शन चुनें। आपकी स्क्रीन कभी आपके फ़ोन से बाहर नहीं जाती।', // NEEDS NATIVE REVIEW
        kn: 'ಐಚ್ಛಿಕ ಆಫ್‌ಲೈನ್ ಪಠ್ಯ ಓದುವಿಕೆ (ಒಂದು ಭಾಷೆಗೆ ಸುಮಾರು 10–15 MB). ವೈ-ಫೈ ಮಾತ್ರ ಅಥವಾ ಯಾವುದೇ ಸಂಪರ್ಕ ಆರಿಸಿ. ನಿಮ್ಮ ಸ್ಕ್ರೀನ್ ಎಂದಿಗೂ ನಿಮ್ಮ ಫೋನ್ ಬಿಟ್ಟು ಹೋಗುವುದಿಲ್ಲ.', // NEEDS NATIVE REVIEW
        te: 'ఐచ్ఛిక ఆఫ్‌లైన్ టెక్స్ట్ రీడింగ్ (ఒక్కో భాషకు సుమారు 10–15 MB). వై-ఫై మాత్రమే లేదా ఏ కనెక్షన్ అయినా ఎంచుకోండి. మీ స్క్రీన్ ఎప్పుడూ మీ ఫోన్ దాటి వెళ్ళదు.', // NEEDS NATIVE REVIEW
        ml: 'ഓപ്ഷണൽ ഓഫ്‌ലൈൻ ടെക്സ്റ്റ് വായന (ഒരു ഭാഷയ്ക്ക് ഏകദേശം 10–15 MB). വൈ-ഫൈ മാത്രം അല്ലെങ്കിൽ ഏത് കണക്ഷനും തിരഞ്ഞെടുക്കൂ. നിങ്ങളുടെ സ്ക്രീൻ ഒരിക്കലും ഫോൺ വിട്ട് പോകില്ല.', // NEEDS NATIVE REVIEW
      );

  static String wifiOnlyLabel(AppLanguage lang) => pickLang(
        lang,
        en: 'Download on Wi-Fi only',
        ta: 'வை-ஃபையில் மட்டும் பதிவிறக்கு', // NEEDS NATIVE REVIEW
        hi: 'केवल वाई-फ़ाई पर डाउनलोड करें', // NEEDS NATIVE REVIEW
        kn: 'ವೈ-ಫೈನಲ್ಲಿ ಮಾತ್ರ ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ', // NEEDS NATIVE REVIEW
        te: 'వై-ఫైలో మాత్రమే డౌన్‌లోడ్ చేయండి', // NEEDS NATIVE REVIEW
        ml: 'വൈ-ഫൈയിൽ മാത്രം ഡൗൺലോഡ് ചെയ്യുക', // NEEDS NATIVE REVIEW
      );

  static String downloadButton(AppLanguage lang) => pickLang(
        lang,
        en: 'Download reading models',
        ta: 'வாசிப்பு மாதிரிகளைப் பதிவிறக்கு', // NEEDS NATIVE REVIEW
        hi: 'रीडिंग मॉडल डाउनलोड करें', // NEEDS NATIVE REVIEW
        kn: 'ಓದುವ ಮಾಡೆಲ್‌ಗಳನ್ನು ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ', // NEEDS NATIVE REVIEW
        te: 'రీడింగ్ మోడల్స్ డౌన్‌లోడ్ చేయండి', // NEEDS NATIVE REVIEW
        ml: 'വായന മോഡലുകൾ ഡൗൺലോഡ് ചെയ്യുക', // NEEDS NATIVE REVIEW
      );

  static String progress(AppLanguage lang) => pickLang(
        lang,
        en: 'Downloading on-device reading models…',
        ta: 'சாதன வாசிப்பு மாதிரிகள் பதிவிறக்கப்படுகின்றன…', // NEEDS NATIVE REVIEW
        hi: 'ऑन-डिवाइस रीडिंग मॉडल डाउनलोड हो रहे हैं…', // NEEDS NATIVE REVIEW
        kn: 'ಫೋನ್‌ನ ಓದುವ ಮಾಡೆಲ್‌ಗಳು ಡೌನ್‌ಲೋಡ್ ಆಗುತ್ತಿವೆ…', // NEEDS NATIVE REVIEW
        te: 'ఫోన్ రీడింగ్ మోడల్స్ డౌన్‌లోడ్ అవుతున్నాయి…', // NEEDS NATIVE REVIEW
        ml: 'ഫോണിലെ വായന മോഡലുകൾ ഡൗൺലോഡ് ചെയ്യുന്നു…', // NEEDS NATIVE REVIEW
      );

  static String failed(AppLanguage lang) => pickLang(
        lang,
        en: 'Download failed. Guidance still works without text recognition.',
        ta: 'பதிவிறக்கம் தோல்வியுற்றது. உரை அங்கீகாரம் இல்லாமல் வழிகாட்டல் தொடரும்.', // NEEDS NATIVE REVIEW
        hi: 'डाउनलोड विफल रहा। बिना टेक्स्ट पहचान के मार्गदर्शन जारी रहेगा।', // NEEDS NATIVE REVIEW
        kn: 'ಡೌನ್‌ಲೋಡ್ ವಿಫಲವಾಯಿತು. ಪಠ್ಯ ಗುರುತಿಸುವಿಕೆ ಇಲ್ಲದೆಯೂ ಮಾರ್ಗದರ್ಶನ ಮುಂದುವರಿಯುತ್ತದೆ.', // NEEDS NATIVE REVIEW
        te: 'డౌన్‌లోడ్ విఫలమైంది. టెక్స్ట్ గుర్తింపు లేకున్నా మార్గదర్శనం కొనసాగుతుంది.', // NEEDS NATIVE REVIEW
        ml: 'ഡൗൺലോഡ് പരാജയപ്പെട്ടു. ടെക്സ്റ്റ് തിരിച്ചറിയൽ ഇല്ലാതെയും മാർഗനിർദേശം തുടരും.', // NEEDS NATIVE REVIEW
      );

  static String unconfigured(AppLanguage lang) => pickLang(
        lang,
        en: 'Model download host not configured yet.',
        ta: 'மாதிரி பதிவிறக்க முகவரி இன்னும் அமைக்கப்படவில்லை.', // NEEDS NATIVE REVIEW
        hi: 'मॉडल डाउनलोड होस्ट अभी सेट नहीं है।', // NEEDS NATIVE REVIEW
        kn: 'ಮಾಡೆಲ್ ಡೌನ್‌ಲೋಡ್ ಹೋಸ್ಟ್ ಇನ್ನೂ ಹೊಂದಿಸಿಲ್ಲ.', // NEEDS NATIVE REVIEW
        te: 'మోడల్ డౌన్‌లోడ్ హోస్ట్ ఇంకా సెట్ చేయలేదు.', // NEEDS NATIVE REVIEW
        ml: 'മോഡൽ ഡൗൺലോഡ് ഹോസ്റ്റ് ഇതുവരെ സജ്ജമാക്കിയിട്ടില്ല.', // NEEDS NATIVE REVIEW
      );

  static String notDownloaded(AppLanguage lang) => pickLang(
        lang,
        en: 'Not downloaded yet.',
        ta: 'இன்னும் பதிவிறக்கப்படவில்லை.', // NEEDS NATIVE REVIEW
        hi: 'अभी डाउनलोड नहीं किया गया।', // NEEDS NATIVE REVIEW
        kn: 'ಇನ್ನೂ ಡೌನ್‌ಲೋಡ್ ಆಗಿಲ್ಲ.', // NEEDS NATIVE REVIEW
        te: 'ఇంకా డౌన్‌లోడ్ కాలేదు.', // NEEDS NATIVE REVIEW
        ml: 'ഇതുവരെ ഡൗൺലോഡ് ചെയ്തിട്ടില്ല.', // NEEDS NATIVE REVIEW
      );

  static String ready(AppLanguage lang, double mb) {
    final formatted = mb.toStringAsFixed(1);
    return pickLang(
      lang,
      en: 'Ready offline ($formatted MB stored on device).',
      ta: 'ஆஃப்லைனில் தயார் ($formatted MB சாதனத்தில் சேமிக்கப்பட்டது).', // NEEDS NATIVE REVIEW
      hi: 'ऑफ़लाइन तैयार (फ़ोन में $formatted MB)।', // NEEDS NATIVE REVIEW
      kn: 'ಆಫ್‌ಲೈನ್‌ಗೆ ಸಿದ್ಧ (ಫೋನ್‌ನಲ್ಲಿ $formatted MB).', // NEEDS NATIVE REVIEW
      te: 'ఆఫ్‌లైన్‌కు సిద్ధం (ఫోన్‌లో $formatted MB).', // NEEDS NATIVE REVIEW
      ml: 'ഓഫ്‌ലൈനിൽ തയ്യാർ (ഫോണിൽ $formatted MB).', // NEEDS NATIVE REVIEW
    );
  }

  static String deleteButton(AppLanguage lang) => pickLang(
        lang,
        en: 'Delete downloaded models',
        ta: 'பதிவிறக்கிய மாதிரிகளை நீக்கு', // NEEDS NATIVE REVIEW
        hi: 'डाउनलोड किए गए मॉडल हटाएँ', // NEEDS NATIVE REVIEW
        kn: 'ಡೌನ್‌ಲೋಡ್ ಮಾಡಿದ ಮಾಡೆಲ್‌ಗಳನ್ನು ಅಳಿಸಿ', // NEEDS NATIVE REVIEW
        te: 'డౌన్‌లోడ్ చేసిన మోడల్స్ తొలగించండి', // NEEDS NATIVE REVIEW
        ml: 'ഡൗൺലോഡ് ചെയ്ത മോഡലുകൾ നീക്കം ചെയ്യുക', // NEEDS NATIVE REVIEW
      );

  static String deletedNotice(AppLanguage lang) => pickLang(
        lang,
        en: 'Downloaded reading models removed from this phone.',
        ta: 'பதிவிறக்கிய வாசிப்பு மாதிரிகள் இந்த ஃபோனிலிருந்து நீக்கப்பட்டன.', // NEEDS NATIVE REVIEW
        hi: 'डाउनलोड किए गए रीडिंग मॉडल इस फ़ोन से हटा दिए गए।', // NEEDS NATIVE REVIEW
        kn: 'ಡೌನ್‌ಲೋಡ್ ಮಾಡಿದ ಓದುವ ಮಾಡೆಲ್‌ಗಳನ್ನು ಈ ಫೋನ್‌ನಿಂದ ತೆಗೆದುಹಾಕಲಾಗಿದೆ.', // NEEDS NATIVE REVIEW
        te: 'డౌన్‌లోడ్ చేసిన రీడింగ్ మోడల్స్ ఈ ఫోన్ నుండి తొలగించబడ్డాయి.', // NEEDS NATIVE REVIEW
        ml: 'ഡൗൺലോഡ് ചെയ്ത വായന മോഡലുകൾ ഈ ഫോണിൽ നിന്ന് നീക്കം ചെയ്തു.', // NEEDS NATIVE REVIEW
      );
}
