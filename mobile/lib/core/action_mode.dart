import 'dart:async';

import 'package:flutter/foundation.dart';

import 'app_language.dart';
import 'saarthi_bridge.dart';

/// "Guide me" (the user taps every step) or "Do it for me" (Saarthi taps, stopping before anything
/// that sends, saves, pays or deletes).
enum AssistMode { guide, action }

/// Reads native status; returns null when the build has no action mode.
typedef ActionStatusReader = Future<Map<String, dynamic>?> Function();

/// Saves consent natively; returns whether native code accepted it.
typedef ActionConsentWriter = Future<bool> Function(bool granted);

/// Keeps the chosen mode on the phone, where the home screen widget shows it too.
typedef AssistModeWriter = Future<void> Function(AssistMode mode);

/// Starts a native run; false when it could not start.
typedef ActionRunStarter = Future<bool> Function(
  String goal,
  String languageCode,
  String? backendUrl,
  String? deviceJwt,
  bool visionConsent,
);

/// Starts guide mode on the action loop: Saarthi points, the user does every step.
typedef GuideRunStarter = Future<bool> Function(String goal, String languageCode, String? backendUrl, String? deviceJwt);

/// "Do it for me" state for the UI. Only the action build reports [available]; in the guide build
/// nothing here is ever shown. Consent is stored natively and is OFF until the user agrees.
/// The mode is the one last chosen, here or on the home screen widget; without consent it is guide.
class ActionMode {
  static final ValueNotifier<bool> available = ValueNotifier(false);
  static final ValueNotifier<bool> consent = ValueNotifier(false);
  static final ValueNotifier<AssistMode> mode = ValueNotifier(AssistMode.guide);

  /// Guide mode runs on the action loop. False in the guide build, and when the old guide was chosen.
  static bool guideLoop = false;

  @visibleForTesting
  static GuideRunStarter startGuide = _bridgeGuide;

  static Future<bool> _bridgeGuide(String goal, String lang, String? url, String? jwt) => SaarthiBridge.actionStart(
        goal: goal, languageCode: lang, backendUrl: url, deviceJwt: jwt, visionConsent: false, guide: true);

  @visibleForTesting
  static ActionStatusReader readStatus = SaarthiBridge.actionModeStatus;

  @visibleForTesting
  static ActionConsentWriter writeConsent = SaarthiBridge.actionSetConsent;

  @visibleForTesting
  static AssistModeWriter writeMode = _bridgeMode;

  static Future<void> _bridgeMode(AssistMode m) => SaarthiBridge.actionSetMode(m.name);

  @visibleForTesting
  static ActionRunStarter startRun = _bridgeStart;

  static Future<bool> _bridgeStart(String goal, String lang, String? url, String? jwt, bool vision) =>
      SaarthiBridge.actionStart(goal: goal, languageCode: lang, backendUrl: url, deviceJwt: jwt, visionConsent: vision);

  /// Starts a run on the phone; false when it could not start.
  static Future<bool> start(String goal, String languageCode, String? backendUrl, String? deviceJwt, bool visionConsent) =>
      startRun(goal, languageCode, backendUrl, deviceJwt, visionConsent);

  /// True when the next guidance request should be done for the user.
  static bool get active => available.value && consent.value && mode.value == AssistMode.action;

  static Future<void> refresh() async {
    final s = await readStatus();
    available.value = s?['available'] == true;
    guideLoop = available.value && s?['guideLoop'] == true;
    consent.value = available.value && s?['consent'] == true;
    final saved = s?['mode'];
    if (!consent.value) {
      mode.value = AssistMode.guide;
    } else if (saved is String) {
      mode.value = saved == AssistMode.action.name ? AssistMode.action : AssistMode.guide;
    }
  }

  /// Granting turns action mode on. Revoking stops any run natively and goes back to guide mode.
  static Future<bool> setConsent(bool granted) async {
    if (!granted) {
      consent.value = false;
      mode.value = AssistMode.guide;
    }
    final ok = await writeConsent(granted);
    if (granted && ok) {
      consent.value = true;
      mode.value = AssistMode.action;
      await writeMode(AssistMode.action);
    }
    return ok;
  }

  /// Choosing action without consent does nothing: the caller shows [ActionModeDisclosure] first.
  static bool select(AssistMode m) {
    if (m == AssistMode.action && !(available.value && consent.value)) return false;
    mode.value = m;
    if (available.value) unawaited(writeMode(m));
    return true;
  }

  @visibleForTesting
  static void reset() {
    available.value = false;
    guideLoop = false;
    startGuide = _bridgeGuide;
    consent.value = false;
    mode.value = AssistMode.guide;
    readStatus = SaarthiBridge.actionModeStatus;
    writeConsent = SaarthiBridge.actionSetConsent;
    writeMode = _bridgeMode;
    startRun = _bridgeStart;
  }
}

/// The one-time consent text, in all six languages.
class ActionModeDisclosure {
  /// The two sides of the home screen switch.
  static String guideLabel(AppLanguage lang) => pickLang(
        lang,
        en: 'Guide',
        ta: 'வழிகாட்டு',
        hi: 'गाइड',
        kn: 'ಗೈಡ್', // NEEDS NATIVE REVIEW
        te: 'గైడ్', // NEEDS NATIVE REVIEW
        ml: 'ഗൈഡ്', // NEEDS NATIVE REVIEW
      );

  static String actionLabel(AppLanguage lang) => pickLang(
        lang,
        en: 'Action',
        ta: 'ஆக்ஷன்',
        hi: 'एक्शन',
        kn: 'ಆಕ್ಷನ್', // NEEDS NATIVE REVIEW
        te: 'యాక్షన్', // NEEDS NATIVE REVIEW
        ml: 'ആക്ഷൻ', // NEEDS NATIVE REVIEW
      );

  /// Name of the mode on the green pill while it is on.
  static String modeName(AppLanguage lang) => pickLang(
        lang,
        en: 'Action Mode',
        ta: 'ஆக்ஷன் மோட்',
        hi: 'एक्शन मोड',
        kn: 'ಆಕ್ಷನ್ ಮೋಡ್', // NEEDS NATIVE REVIEW
        te: 'యాక్షన్ మోడ్', // NEEDS NATIVE REVIEW
        ml: 'ആക്ഷൻ മോഡ്', // NEEDS NATIVE REVIEW
      );

  /// Said once, before Saarthi leaves its own screen to start.
  static String starting(AppLanguage lang) => pickLang(
        lang,
        en: "I'll do that for you.",
        ta: 'சரி, நானே செய்கிறேன்.',
        hi: 'ठीक है, मैं करता हूँ।',
        kn: 'ಸರಿ, ನಾನೇ ಮಾಡುತ್ತೇನೆ.',
        te: 'సరే, నేనే చేస్తాను.',
        ml: 'ശരി, ഞാൻ ചെയ്യാം.',
      );

  /// The same for guide mode.
  static String startingGuide(AppLanguage lang) => pickLang(
        lang,
        en: "I'll show you how.",
        ta: 'எப்படி என்று காட்டுகிறேன்.', // NEEDS NATIVE REVIEW
        hi: 'मैं आपको दिखाता हूँ।', // NEEDS NATIVE REVIEW
        kn: 'ಹೇಗೆಂದು ತೋರಿಸುತ್ತೇನೆ.', // NEEDS NATIVE REVIEW
        te: 'ఎలాగో చూపిస్తాను.', // NEEDS NATIVE REVIEW
        ml: 'എങ്ങനെയെന്ന് കാണിക്കാം.', // NEEDS NATIVE REVIEW
      );

  static String title(AppLanguage lang) => pickLang(
        lang,
        en: 'Let Saarthi tap for you?',
        ta: 'சாரதி உங்களுக்காகத் தட்டலாமா?',
        hi: 'क्या सारथी आपके लिए टैप करे?',
        kn: 'ಸಾರಥಿ ನಿಮಗಾಗಿ ಒತ್ತಬಹುದೇ?',
        te: 'సారథి మీ కోసం నొక్కవచ్చా?',
        ml: 'സാരഥി നിങ്ങൾക്കായി ടാപ്പ് ചെയ്യട്ടേ?',
      );

  static String body(AppLanguage lang) => pickLang(
        lang,
        en: 'Saarthi will tap and type on your phone to finish the task you ask for. '
            'It reads the screen (passwords and OTPs are hidden) and sends that text to Saarthi\'s server. '
            'It always asks you before anything that sends, saves, pays or deletes, and it never makes payments or calls. '
            'Press the red Stop button at any time. You can turn this off in Settings.',
        ta: 'நீங்கள் கேட்கும் வேலையை முடிக்க சாரதி உங்கள் போனில் தட்டி, தட்டச்சு செய்யும். '
            'திரையைப் படித்து (கடவுச்சொல், OTP மறைக்கப்படும்) அந்த உரையை சாரதி சர்வருக்கு அனுப்பும். '
            'அனுப்புவது, சேமிப்பது, பணம் செலுத்துவது, நீக்குவது எதற்கும் முன் உங்களிடம் கேட்கும்; பணம் செலுத்தவோ அழைக்கவோ செய்யாது. '
            'எப்போது வேண்டுமானாலும் சிவப்பு நிறுத்து பொத்தானை அழுத்துங்கள். அமைப்புகளில் இதை அணைக்கலாம்.',
        hi: 'आपका बताया काम पूरा करने के लिए सारथी आपके फ़ोन पर टैप और टाइप करेगा। '
            'यह स्क्रीन पढ़ता है (पासवर्ड और OTP छिपे रहते हैं) और वह टेक्स्ट सारथी के सर्वर को भेजता है। '
            'भेजने, सेव करने, पैसे देने या मिटाने से पहले यह हमेशा आपसे पूछेगा; यह कभी पेमेंट या कॉल नहीं करता। '
            'कभी भी लाल रोकें बटन दबाइए। इसे सेटिंग्स में बंद कर सकते हैं।',
        kn: 'ನೀವು ಕೇಳಿದ ಕೆಲಸ ಮುಗಿಸಲು ಸಾರಥಿ ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲಿ ಒತ್ತುತ್ತದೆ ಮತ್ತು ಟೈಪ್ ಮಾಡುತ್ತದೆ. '
            'ಅದು ಪರದೆಯನ್ನು ಓದುತ್ತದೆ (ಪಾಸ್‌ವರ್ಡ್, OTP ಮರೆಮಾಡಲಾಗುತ್ತದೆ) ಮತ್ತು ಆ ಪಠ್ಯವನ್ನು ಸಾರಥಿ ಸರ್ವರ್‌ಗೆ ಕಳುಹಿಸುತ್ತದೆ. '
            'ಕಳುಹಿಸುವ, ಉಳಿಸುವ, ಹಣ ಪಾವತಿಸುವ ಅಥವಾ ಅಳಿಸುವ ಮೊದಲು ಯಾವಾಗಲೂ ನಿಮ್ಮನ್ನು ಕೇಳುತ್ತದೆ; ಪಾವತಿ ಅಥವಾ ಕರೆ ಮಾಡುವುದಿಲ್ಲ. '
            'ಯಾವಾಗ ಬೇಕಾದರೂ ಕೆಂಪು ನಿಲ್ಲಿಸಿ ಬಟನ್ ಒತ್ತಿ. ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಇದನ್ನು ಆಫ್ ಮಾಡಬಹುದು.',
        te: 'మీరు అడిగిన పని పూర్తి చేయడానికి సారథి మీ ఫోన్‌లో నొక్కుతుంది, టైప్ చేస్తుంది. '
            'ఇది స్క్రీన్‌ను చదువుతుంది (పాస్‌వర్డ్, OTP దాచబడతాయి) ఆ టెక్స్ట్‌ను సారథి సర్వర్‌కు పంపుతుంది. '
            'పంపడం, సేవ్ చేయడం, డబ్బు చెల్లించడం లేదా తొలగించడం ముందు ఎప్పుడూ మిమ్మల్ని అడుగుతుంది; చెల్లింపులు లేదా కాల్స్ చేయదు. '
            'ఎప్పుడైనా ఎరుపు ఆపు బటన్ నొక్కండి. దీన్ని సెట్టింగ్స్‌లో ఆఫ్ చేయవచ్చు.',
        ml: 'നിങ്ങൾ ആവശ്യപ്പെടുന്ന ജോലി പൂർത്തിയാക്കാൻ സാരഥി നിങ്ങളുടെ ഫോണിൽ ടാപ്പ് ചെയ്യുകയും ടൈപ്പ് ചെയ്യുകയും ചെയ്യും. '
            'ഇത് സ്ക്രീൻ വായിക്കുന്നു (പാസ്‌വേഡും OTP-യും മറച്ചിരിക്കും), ആ എഴുത്ത് സാരഥി സെർവറിലേക്ക് അയക്കുന്നു. '
            'അയക്കുക, സേവ് ചെയ്യുക, പണം നൽകുക, ഇല്ലാതാക്കുക എന്നിവയ്ക്ക് മുമ്പ് എപ്പോഴും നിങ്ങളോട് ചോദിക്കും; പണമിടപാടോ കോളോ ചെയ്യില്ല. '
            'എപ്പോൾ വേണമെങ്കിലും ചുവന്ന നിർത്തുക ബട്ടൺ അമർത്തുക. സെറ്റിംഗ്സിൽ ഇത് ഓഫ് ചെയ്യാം.',
      );

  static String agree(AppLanguage lang) =>
      pickLang(lang, en: 'I agree', ta: 'ஒப்புக்கொள்கிறேன்', hi: 'मैं सहमत हूँ', kn: 'ನಾನು ಒಪ್ಪುತ್ತೇನೆ', te: 'నేను అంగీకరిస్తున్నాను', ml: 'ഞാൻ സമ്മതിക്കുന്നു');

  static String notNow(AppLanguage lang) =>
      pickLang(lang, en: 'Not now', ta: 'இப்போது வேண்டாம்', hi: 'अभी नहीं', kn: 'ಈಗ ಬೇಡ', te: 'ఇప్పుడు వద్దు', ml: 'ഇപ്പോൾ വേണ്ട');

  static String settingsTitle(AppLanguage lang) => pickLang(
        lang,
        en: 'Do it for me',
        ta: 'நீங்களே செய்யுங்கள்',
        hi: 'आप कर दीजिए',
        kn: 'ನೀವೇ ಮಾಡಿ',
        te: 'మీరే చేయండి',
        ml: 'നിങ്ങൾ ചെയ്തുതരൂ',
      );

  static String settingsSubtitle(AppLanguage lang) => pickLang(
        lang,
        en: 'Saarthi may tap and type for you. It always asks before sending or saving.',
        ta: 'சாரதி உங்களுக்காகத் தட்டி தட்டச்சு செய்யலாம். அனுப்பும் அல்லது சேமிக்கும் முன் எப்போதும் கேட்கும்.',
        hi: 'सारथी आपके लिए टैप और टाइप कर सकता है। भेजने या सेव करने से पहले हमेशा पूछेगा।',
        kn: 'ಸಾರಥಿ ನಿಮಗಾಗಿ ಒತ್ತಬಹುದು ಮತ್ತು ಟೈಪ್ ಮಾಡಬಹುದು. ಕಳುಹಿಸುವ ಅಥವಾ ಉಳಿಸುವ ಮೊದಲು ಯಾವಾಗಲೂ ಕೇಳುತ್ತದೆ.',
        te: 'సారథి మీ కోసం నొక్కి టైప్ చేయగలదు. పంపే లేదా సేవ్ చేసే ముందు ఎప్పుడూ అడుగుతుంది.',
        ml: 'സാരഥി നിങ്ങൾക്കായി ടാപ്പ് ചെയ്യാനും ടൈപ്പ് ചെയ്യാനും കഴിയും. അയക്കുന്നതിനോ സേവ് ചെയ്യുന്നതിനോ മുമ്പ് എപ്പോഴും ചോദിക്കും.',
      );
}
