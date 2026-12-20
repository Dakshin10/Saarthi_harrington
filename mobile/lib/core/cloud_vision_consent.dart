import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app_language.dart';
import 'saarthi_bridge.dart';

/// Visual intelligence Phase 3: Cloud Vision consent. Separate from Smart sight (on-device only).
/// ON by default (owner decision, 2026-12-19): the [CloudVisionDisclosure] text is part of what the user
/// agrees to when setting Saarthi up, and nothing asks again. Settings can turn it off, and it stays off.
@immutable
class CloudVisionConsentState {
  const CloudVisionConsentState({this.granted = false, this.disclosureVersion});

  final bool granted;
  final String? disclosureVersion;
}

/// Sends the choice to the server; returns the server master switch (null when unreachable).
typedef CloudVisionConsentSender = Future<bool?> Function(bool granted, String disclosureVersion);

class CloudVisionConsentStore {
  static const _granted = 'cloud_vision_consent';
  static const _version = 'cloud_vision_disclosure_version';
  static const _serverEnabled = 'cloud_vision_server_enabled';

  static final ValueNotifier<CloudVisionConsentState> current = ValueNotifier(const CloudVisionConsentState());

  static Future<CloudVisionConsentState> load() async {
    var s = const CloudVisionConsentState();
    try {
      final p = await SharedPreferences.getInstance();
      final granted = p.getBool(_granted) ?? true;
      // A consent given to an older text (another processor) does not cover the text shown now.
      final version = p.getString(_version) ?? CloudVisionDisclosure.version;
      final current = granted && version == CloudVisionDisclosure.version;
      s = CloudVisionConsentState(granted: current, disclosureVersion: current ? version : null);
    } catch (_) {}
    current.value = s;
    return s;
  }

  /// At app start, on a phone that finished setup: tells the native code and the server that vision is on,
  /// unless the user turned it off. Also learns whether the server has its vision switch on.
  static Future<void> keepOn(CloudVisionConsentSender send) async {
    final s = await load();
    if (s.granted) await set(granted: true, send: send);
  }

  /// Saves on the phone, tells native code, and tells the server (if [send] is given).
  /// Revoking takes effect on the phone first, even if the server cannot be reached.
  static Future<void> set({required bool granted, CloudVisionConsentSender? send}) async {
    final version = granted ? CloudVisionDisclosure.version : null;
    current.value = CloudVisionConsentState(granted: granted, disclosureVersion: version);
    bool serverEnabled = false;
    try {
      final p = await SharedPreferences.getInstance();
      await p.setBool(_granted, granted);
      if (version == null) {
        await p.remove(_version);
      } else {
        await p.setString(_version, version);
      }
      serverEnabled = p.getBool(_serverEnabled) ?? false;
    } catch (_) {}
    // Phone side first: a revoke must stop uploads even when offline.
    await SaarthiBridge.applyCloudVisionConsent(granted: granted, disclosureVersion: version, serverEnabled: serverEnabled);
    if (send == null) return;
    final reported = await send(granted, CloudVisionDisclosure.version);
    if (reported == null) return;
    try {
      final p = await SharedPreferences.getInstance();
      await p.setBool(_serverEnabled, reported);
    } catch (_) {}
    await SaarthiBridge.applyCloudVisionConsent(granted: granted, disclosureVersion: version, serverEnabled: reported);
  }
}

/// The exact text the user agrees to. Changing the text must change [version].
class CloudVisionDisclosure {
  static const version = '2026-12-13';

  static String title(AppLanguage lang) => pickLang(
        lang,
        en: 'Allow Cloud Vision?',
        ta: 'கிளவுட் பார்வையை அனுமதிக்கவா?',
        hi: 'क्लाउड विज़न की अनुमति दें?',
        kn: 'ಕ್ಲೌಡ್ ವಿಷನ್ ಅನುಮತಿಸಬೇಕೇ?',
        te: 'క్లౌడ్ విజన్‌ను అనుమతించాలా?',
        ml: 'ക്ലൗഡ് വിഷൻ അനുവദിക്കണോ?',
      );

  static String body(AppLanguage lang) => pickLang(
        lang,
        en: 'What it does: when Saarthi cannot find the next button on your phone by itself, it can send part of your screen to an online AI to help pick the right button. You still tap everything yourself.\n\n'
            'What leaves your phone: a small, blurred picture of part of the screen, with numbered boxes, button names Saarthi already read, and what you asked Saarthi to do. Saarthi blurs all the words it finds on the phone before sending.\n\n'
            'Who processes it: Saarthi\'s server, which asks Google (model Gemini 4 Hydrogen). If that is not available, it asks Groq (model Qwen 3.8 27B). Saarthi does not store the picture.\n\n'
            'Limits: blurring is automatic and can miss things. Protected screens (many bank, payment and password screens) are never captured. If Saarthi cannot blur a screen safely, nothing is sent. Do not use it on screens with private information.\n\n'
            'This is separate from Smart sight, which stays on your phone. You can turn Cloud Vision off here at any time.',
        ta: 'இது என்ன செய்கிறது: அடுத்த பொத்தானை சாரதியால் தானே கண்டுபிடிக்க முடியாதபோது, சரியான பொத்தானைத் தேர்ந்தெடுக்க உங்கள் திரையின் ஒரு பகுதியை ஆன்லைன் AI-க்கு அனுப்பலாம். எல்லாவற்றையும் நீங்களே தட்டுவீர்கள்.\n\n'
            'உங்கள் ஃபோனிலிருந்து என்ன போகும்: திரையின் ஒரு பகுதியின் சிறிய, மங்கலான படம், எண்ணிட்ட பெட்டிகளுடன், சாரதி ஏற்கனவே படித்த பொத்தான் பெயர்கள், மற்றும் நீங்கள் சாரதியிடம் கேட்ட பணி. அனுப்பும் முன் ஃபோனில் கண்டுபிடித்த எல்லா எழுத்துகளையும் சாரதி மங்கலாக்கும்.\n\n'
            'யார் கையாள்கிறார்கள்: சாரதியின் சர்வர், அது Google-இடம் (மாடல் Gemini 4 Hydrogen) கேட்கும். அது கிடைக்காவிட்டால் Groq-இடம் (மாடல் Qwen 3.8 27B) கேட்கும். சாரதி படத்தைச் சேமிக்காது.\n\n'
            'வரம்புகள்: மங்கலாக்குதல் தானியங்கியானது, சிலவற்றைத் தவறவிடலாம். பாதுகாக்கப்பட்ட திரைகள் (பல வங்கி, பணம் செலுத்தும், கடவுச்சொல் திரைகள்) ஒருபோதும் படம் எடுக்கப்படாது. ஒரு திரையைப் பாதுகாப்பாக மங்கலாக்க முடியாவிட்டால், எதுவும் அனுப்பப்படாது. தனிப்பட்ட தகவல் உள்ள திரைகளில் பயன்படுத்த வேண்டாம்.\n\n'
            'இது ஸ்மார்ட் பார்வையிலிருந்து தனி; ஸ்மார்ட் பார்வை உங்கள் ஃபோனிலேயே இருக்கும். எப்போது வேண்டுமானாலும் இங்கே கிளவுட் பார்வையை அணைக்கலாம்.',
        hi: 'यह क्या करता है: जब सारथी खुद अगला बटन नहीं ढूँढ पाता, तो सही बटन चुनने में मदद के लिए वह आपकी स्क्रीन का एक हिस्सा ऑनलाइन AI को भेज सकता है। टैप आप खुद ही करेंगे।\n\n'
            'आपके फ़ोन से क्या जाता है: स्क्रीन के एक हिस्से की छोटी, धुंधली तस्वीर, नंबर वाले बॉक्स के साथ, वे बटन नाम जो सारथी पहले ही पढ़ चुका है, और आपने सारथी से क्या करने को कहा। भेजने से पहले सारथी फ़ोन पर मिले सभी शब्दों को धुंधला कर देता है।\n\n'
            'इसे कौन प्रोसेस करता है: सारथी का सर्वर, जो Google (मॉडल Gemini 4 Hydrogen) से पूछता है। वह उपलब्ध न हो तो Groq (मॉडल Qwen 3.8 27B) से पूछता है। सारथी तस्वीर सेव नहीं करता।\n\n'
            'सीमाएँ: धुंधला करना अपने-आप होता है और कुछ छूट सकता है। सुरक्षित स्क्रीन (कई बैंक, भुगतान और पासवर्ड स्क्रीन) कभी कैप्चर नहीं होतीं। अगर सारथी किसी स्क्रीन को सुरक्षित रूप से धुंधला नहीं कर पाता, तो कुछ नहीं भेजा जाता। निजी जानकारी वाली स्क्रीन पर इसका उपयोग न करें।\n\n'
            'यह स्मार्ट दृष्टि से अलग है, जो आपके फ़ोन पर ही रहती है। आप क्लाउड विज़न को यहाँ कभी भी बंद कर सकते हैं।',
        kn: 'ಇದು ಏನು ಮಾಡುತ್ತದೆ: ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲಿ ಮುಂದಿನ ಬಟನ್ ಅನ್ನು ಸಾರಥಿ ತಾನೇ ಹುಡುಕಲಾಗದಿದ್ದಾಗ, ಸರಿಯಾದ ಬಟನ್ ಆರಿಸಲು ನಿಮ್ಮ ಸ್ಕ್ರೀನ್‌ನ ಒಂದು ಭಾಗವನ್ನು ಆನ್‌ಲೈನ್ AI ಗೆ ಕಳುಹಿಸಬಹುದು. ಟ್ಯಾಪ್ ಮಾಡುವುದು ನೀವೇ.\n\n'
            'ನಿಮ್ಮ ಫೋನ್‌ನಿಂದ ಏನು ಹೋಗುತ್ತದೆ: ಸ್ಕ್ರೀನ್‌ನ ಒಂದು ಭಾಗದ ಚಿಕ್ಕ, ಮಸುಕಾದ ಚಿತ್ರ, ಸಂಖ್ಯೆ ಇರುವ ಪೆಟ್ಟಿಗೆಗಳೊಂದಿಗೆ, ಸಾರಥಿ ಈಗಾಗಲೇ ಓದಿದ ಬಟನ್ ಹೆಸರುಗಳು, ಮತ್ತು ನೀವು ಸಾರಥಿಗೆ ಮಾಡಲು ಹೇಳಿದ ಕೆಲಸ. ಕಳುಹಿಸುವ ಮೊದಲು ಫೋನ್‌ನಲ್ಲಿ ಸಿಕ್ಕ ಎಲ್ಲಾ ಪದಗಳನ್ನು ಸಾರಥಿ ಮಸುಕು ಮಾಡುತ್ತದೆ.\n\n'
            'ಇದನ್ನು ಯಾರು ಸಂಸ್ಕರಿಸುತ್ತಾರೆ: ಸಾರಥಿಯ ಸರ್ವರ್, ಅದು Google (ಮಾಡೆಲ್ Gemini 4 Hydrogen) ಅನ್ನು ಕೇಳುತ್ತದೆ. ಅದು ಲಭ್ಯವಿಲ್ಲದಿದ್ದರೆ Groq (ಮಾಡೆಲ್ Qwen 3.8 27B) ಅನ್ನು ಕೇಳುತ್ತದೆ. ಸಾರಥಿ ಚಿತ್ರವನ್ನು ಉಳಿಸುವುದಿಲ್ಲ.\n\n'
            'ಮಿತಿಗಳು: ಮಸುಕು ಮಾಡುವುದು ಸ್ವಯಂಚಾಲಿತ, ಕೆಲವು ತಪ್ಪಿಹೋಗಬಹುದು. ಸುರಕ್ಷಿತ ಸ್ಕ್ರೀನ್‌ಗಳನ್ನು (ಅನೇಕ ಬ್ಯಾಂಕ್, ಪಾವತಿ ಮತ್ತು ಪಾಸ್‌ವರ್ಡ್ ಸ್ಕ್ರೀನ್‌ಗಳು) ಎಂದಿಗೂ ಸೆರೆಹಿಡಿಯುವುದಿಲ್ಲ. ಸಾರಥಿಗೆ ಸ್ಕ್ರೀನ್ ಅನ್ನು ಸುರಕ್ಷಿತವಾಗಿ ಮಸುಕು ಮಾಡಲು ಆಗದಿದ್ದರೆ, ಏನನ್ನೂ ಕಳುಹಿಸುವುದಿಲ್ಲ. ಖಾಸಗಿ ಮಾಹಿತಿ ಇರುವ ಸ್ಕ್ರೀನ್‌ಗಳಲ್ಲಿ ಇದನ್ನು ಬಳಸಬೇಡಿ.\n\n'
            'ಇದು ಸ್ಮಾರ್ಟ್ ದೃಷ್ಟಿಯಿಂದ ಬೇರೆ, ಅದು ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲೇ ಇರುತ್ತದೆ. ನೀವು ಕ್ಲೌಡ್ ವಿಷನ್ ಅನ್ನು ಇಲ್ಲಿ ಯಾವಾಗ ಬೇಕಾದರೂ ಆಫ್ ಮಾಡಬಹುದು.',
        te: 'ఇది ఏమి చేస్తుంది: మీ ఫోన్‌లో తదుపరి బటన్‌ను సారథి స్వయంగా కనుగొనలేనప్పుడు, సరైన బటన్ ఎంచుకోవడానికి మీ స్క్రీన్‌లో ఒక భాగాన్ని ఆన్‌లైన్ AI కి పంపవచ్చు. ట్యాప్ మాత్రం మీరే చేస్తారు.\n\n'
            'మీ ఫోన్ నుండి ఏమి వెళ్తుంది: స్క్రీన్‌లో ఒక భాగపు చిన్న, మసకబారిన చిత్రం, అంకెల పెట్టెలతో, సారథి ఇప్పటికే చదివిన బటన్ పేర్లు, మరియు మీరు సారథిని చేయమని అడిగిన పని. పంపే ముందు ఫోన్‌లో కనిపించిన అన్ని పదాలను సారథి మసకబారుస్తుంది.\n\n'
            'దీన్ని ఎవరు ప్రాసెస్ చేస్తారు: సారథి సర్వర్, అది Google (మోడల్ Gemini 4 Hydrogen) ను అడుగుతుంది. అది అందుబాటులో లేకపోతే Groq (మోడల్ Qwen 3.8 27B) ను అడుగుతుంది. సారథి చిత్రాన్ని దాచుకోదు.\n\n'
            'పరిమితులు: మసకబార్చడం ఆటోమేటిక్, కొన్ని తప్పిపోవచ్చు. రక్షిత స్క్రీన్‌లు (చాలా బ్యాంక్, చెల్లింపు, పాస్‌వర్డ్ స్క్రీన్‌లు) ఎప్పుడూ క్యాప్చర్ కావు. సారథి ఒక స్క్రీన్‌ను సురక్షితంగా మసకబార్చలేకపోతే, ఏదీ పంపదు. వ్యక్తిగత సమాచారం ఉన్న స్క్రీన్‌లపై దీన్ని వాడకండి.\n\n'
            'ఇది స్మార్ట్ దృష్టి కంటే వేరు, అది మీ ఫోన్‌లోనే ఉంటుంది. క్లౌడ్ విజన్‌ను మీరు ఇక్కడ ఎప్పుడైనా ఆఫ్ చేయవచ్చు.',
        ml: 'ഇത് എന്ത് ചെയ്യുന്നു: നിങ്ങളുടെ ഫോണിലെ അടുത്ത ബട്ടൺ സാരഥിക്ക് സ്വയം കണ്ടെത്താനാകാത്തപ്പോൾ, ശരിയായ ബട്ടൺ തിരഞ്ഞെടുക്കാൻ സ്ക്രീനിന്റെ ഒരു ഭാഗം ഓൺലൈൻ AI-ക്ക് അയച്ചേക്കാം. ടാപ്പ് ചെയ്യുന്നത് നിങ്ങൾ തന്നെ.\n\n'
            'നിങ്ങളുടെ ഫോണിൽ നിന്ന് എന്ത് പോകുന്നു: സ്ക്രീനിന്റെ ഒരു ഭാഗത്തിന്റെ ചെറിയ, മങ്ങിയ ചിത്രം, നമ്പറിട്ട കള്ളികളോടെ, സാരഥി ഇതിനകം വായിച്ച ബട്ടൺ പേരുകൾ, കൂടാതെ നിങ്ങൾ സാരഥിയോട് ചെയ്യാൻ പറഞ്ഞ കാര്യം. അയക്കുന്നതിന് മുമ്പ് ഫോണിൽ കണ്ട എല്ലാ വാക്കുകളും സാരഥി മങ്ങിക്കും.\n\n'
            'ഇത് ആര് പ്രോസസ് ചെയ്യുന്നു: സാരഥിയുടെ സെർവർ, അത് Google-നോട് (മോഡൽ Gemini 4 Hydrogen) ചോദിക്കുന്നു. അത് ലഭ്യമല്ലെങ്കിൽ Groq-നോട് (മോഡൽ Qwen 3.8 27B) ചോദിക്കുന്നു. സാരഥി ചിത്രം സൂക്ഷിക്കുന്നില്ല.\n\n'
            'പരിമിതികൾ: മങ്ങിക്കൽ സ്വയമേവയാണ്, ചിലത് വിട്ടുപോയേക്കാം. സംരക്ഷിത സ്ക്രീനുകൾ (പല ബാങ്ക്, പേയ്മെന്റ്, പാസ്‌വേഡ് സ്ക്രീനുകൾ) ഒരിക്കലും പകർത്തില്ല. ഒരു സ്ക്രീൻ സുരക്ഷിതമായി മങ്ങിക്കാൻ സാരഥിക്ക് കഴിഞ്ഞില്ലെങ്കിൽ, ഒന്നും അയക്കില്ല. സ്വകാര്യ വിവരങ്ങളുള്ള സ്ക്രീനുകളിൽ ഇത് ഉപയോഗിക്കരുത്.\n\n'
            'ഇത് സ്മാർട്ട് കാഴ്ചയിൽ നിന്ന് വ്യത്യസ്തമാണ്, അത് നിങ്ങളുടെ ഫോണിൽ തന്നെ നിൽക്കും. ക്ലൗഡ് വിഷൻ ഇവിടെ എപ്പോൾ വേണമെങ്കിലും ഓഫ് ചെയ്യാം.',
      );

  static String agree(AppLanguage lang) => pickLang(lang, en: 'I agree, turn on', ta: 'ஒப்புக்கொள்கிறேன், இயக்கு', hi: 'मैं सहमत हूँ, चालू करें', kn: 'ನಾನು ಒಪ್ಪುತ್ತೇನೆ, ಆನ್ ಮಾಡಿ', te: 'నేను అంగీకరిస్తున్నాను, ఆన్ చేయండి', ml: 'ഞാൻ സമ്മതിക്കുന്നു, ഓൺ ചെയ്യൂ');

  static String notNow(AppLanguage lang) => pickLang(lang, en: 'Not now', ta: 'இப்போது வேண்டாம்', hi: 'अभी नहीं', kn: 'ಈಗ ಬೇಡ', te: 'ఇప్పుడు వద్దు', ml: 'ഇപ്പോൾ വേണ്ട');
}
