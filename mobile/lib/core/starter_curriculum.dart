import 'package:shared_preferences/shared_preferences.dart';

import 'app_language.dart';

enum CurriculumTier { everydayBasics, familyMedia, stayingSafe }

class CurriculumTask {
  const CurriculumTask({
    required this.id,
    required this.tier,
    required this.appLabel,
    required this.titleEn,
    required this.titleTa,
    required this.titleHi,
    required this.titleKn,
    required this.titleTe,
    required this.titleMl,
    required this.promptEn,
    required this.promptTa,
    required this.promptHi,
    required this.promptKn,
    required this.promptTe,
    required this.promptMl,
    required this.safePractice,
  });

  final String id;
  final CurriculumTier tier;
  final String appLabel;
  final String titleEn;
  final String titleTa;
  final String titleHi;
  final String titleKn;
  final String titleTe;
  final String titleMl;
  final String promptEn;
  final String promptTa;
  final String promptHi;
  final String promptKn;
  final String promptTe;
  final String promptMl;
  final bool safePractice;

  String titleFor(AppLanguage lang) =>
      pickLang(lang, en: titleEn, ta: titleTa, hi: titleHi, kn: titleKn, te: titleTe, ml: titleMl);

  String promptFor(AppLanguage lang) =>
      pickLang(lang, en: promptEn, ta: promptTa, hi: promptHi, kn: promptKn, te: promptTe, ml: promptMl);
}

class StarterCurriculum {
  static String tierTitle(CurriculumTier tier, AppLanguage lang) => switch (tier) {
        CurriculumTier.everydayBasics => pickLang(
            lang,
            en: 'Everyday Basics',
            ta: 'அன்றாட அடிப்படைகள்',
            hi: 'रोज़मर्रा की बुनियादी बातें',
            kn: 'ದಿನನಿತ್ಯದ ಮೂಲಭೂತಗಳು',
            te: 'రోజువారీ ప్రాథమికాలు',
            ml: 'ദൈനംദിന അടിസ്ഥാനങ്ങൾ',
          ),
        CurriculumTier.familyMedia => pickLang(
            lang,
            en: 'Family, Calls & Media',
            ta: 'குடும்பம், அழைப்புகள் & வீடியோ',
            hi: 'परिवार, कॉल और मीडिया',
            kn: 'ಕುಟುಂಬ, ಕರೆಗಳು ಮತ್ತು ಮೀಡಿಯಾ',
            te: 'కుటుంబం, కాల్స్ & వీడియో',
            ml: 'കുടുംബം, കോളുകൾ & മീഡിയ',
          ),
        CurriculumTier.stayingSafe => pickLang(
            lang,
            en: 'Staying Safe',
            ta: 'பாதுகாப்பாக இருத்தல்',
            hi: 'सुरक्षित रहना',
            kn: 'ಸುರಕ್ಷಿತವಾಗಿರುವುದು',
            te: 'సురక్షితంగా ఉండటం',
            ml: 'സുരക്ഷിതരായിരിക്കാൻ',
          ),
      };

  static const List<CurriculumTask> items = [
    CurriculumTask(
      id: 'sys.font_size',
      tier: CurriculumTier.everydayBasics,
      appLabel: 'Settings',
      titleEn: 'Bigger phone text',
      titleTa: 'எழுத்துக்களைப் பெரிதாக்கு',
      titleHi: 'फ़ोन का टेक्स्ट बड़ा करें',
      titleKn: 'ಫೋನ್ ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಿ',
      titleTe: 'ఫోన్ అక్షరాలు పెద్దవి చేయండి',
      titleMl: 'ഫോണിലെ അക്ഷരം വലുതാക്കുക',
      promptEn: 'Make my phone text bigger',
      promptTa: 'என் ஃபோன் எழுத்தை பெரிதாக்கவும்',
      promptHi: 'मेरे फ़ोन का टेक्स्ट बड़ा करें',
      promptKn: 'ನನ್ನ ಫೋನ್‌ನ ಅಕ್ಷರಗಳನ್ನು ದೊಡ್ಡದು ಮಾಡಿ',
      promptTe: 'నా ఫోన్ అక్షరాలు పెద్దవి చేయండి',
      promptMl: 'എന്റെ ഫോണിലെ അക്ഷരങ്ങൾ വലുതാക്കൂ',
      safePractice: true,
    ),
    CurriculumTask(
      id: 'sys.brightness',
      tier: CurriculumTier.everydayBasics,
      appLabel: 'Settings',
      titleEn: 'Brighter screen',
      titleTa: 'திரை வெளிச்சத்தைக் கூட்டு',
      titleHi: 'स्क्रीन की चमक बढ़ाएँ',
      titleKn: 'ಸ್ಕ್ರೀನ್ ಬೆಳಕು ಹೆಚ್ಚಿಸಿ',
      titleTe: 'స్క్రీన్ వెలుతురు పెంచండి',
      titleMl: 'സ്ക്രീൻ വെളിച്ചം കൂട്ടുക',
      promptEn: 'Make screen brighter',
      promptTa: 'திரை வெளிச்சம் கூட்டவும்',
      promptHi: 'स्क्रीन की चमक बढ़ाएँ',
      promptKn: 'ಸ್ಕ್ರೀನ್ ಬೆಳಕು ಹೆಚ್ಚಿಸಿ',
      promptTe: 'స్క్రీన్ వెలుతురు పెంచండి',
      promptMl: 'സ്ക്രീൻ വെളിച്ചം കൂട്ടൂ',
      safePractice: true,
    ),
    CurriculumTask(
      id: 'sys.torch',
      tier: CurriculumTier.everydayBasics,
      appLabel: 'Quick Settings',
      titleEn: 'Turn on flashlight',
      titleTa: 'டார்ச் லைட் போடு',
      titleHi: 'टॉर्च लाइट चालू करें',
      titleKn: 'ಟಾರ್ಚ್ ಲೈಟ್ ಆನ್ ಮಾಡಿ',
      titleTe: 'టార్చ్ లైట్ ఆన్ చేయండి',
      titleMl: 'ടോർച്ച് ഓൺ ചെയ്യുക',
      promptEn: 'Turn on phone flashlight',
      promptTa: 'டார்ச் லைட் இயக்கவும்',
      promptHi: 'फ़ोन की टॉर्च चालू करें',
      promptKn: 'ಫೋನ್ ಟಾರ್ಚ್ ಆನ್ ಮಾಡಿ',
      promptTe: 'ఫోన్ టార్చ్ ఆన్ చేయండి',
      promptMl: 'ഫോണിലെ ടോർച്ച് ഓൺ ചെയ്യൂ',
      safePractice: true,
    ),
    CurriculumTask(
      id: 'sys.wifi_connect',
      tier: CurriculumTier.everydayBasics,
      appLabel: 'Settings',
      titleEn: 'Connect to Wi-Fi',
      titleTa: 'Wi-Fi இணைக்கவும்',
      titleHi: 'Wi-Fi से जुड़ें',
      titleKn: 'Wi-Fi ಗೆ ಸಂಪರ್ಕಿಸಿ',
      titleTe: 'Wi-Fi కి కనెక్ట్ అవ్వండి',
      titleMl: 'Wi-Fi-ലേക്ക് കണക്റ്റ് ചെയ്യുക',
      promptEn: 'Connect to Wi-Fi',
      promptTa: 'Wi-Fi-ல் இணைக்கவும்',
      promptHi: 'Wi-Fi से कनेक्ट करें',
      promptKn: 'Wi-Fi ಗೆ ಕನೆಕ್ಟ್ ಮಾಡಿ',
      promptTe: 'Wi-Fi కి కనెక్ట్ చేయండి',
      promptMl: 'Wi-Fi-ലേക്ക് കണക്റ്റ് ചെയ്യൂ',
      safePractice: true,
    ),
    CurriculumTask(
      id: 'sys.volume_ring',
      tier: CurriculumTier.everydayBasics,
      appLabel: 'Settings',
      titleEn: 'Louder ringtone',
      titleTa: 'ரிங்டோன் சத்தத்தைக் கூட்டு',
      titleHi: 'रिंगटोन की आवाज़ बढ़ाएँ',
      titleKn: 'ರಿಂಗ್‌ಟೋನ್ ಸದ್ದು ಹೆಚ್ಚಿಸಿ',
      titleTe: 'రింగ్‌టోన్ సౌండ్ పెంచండి',
      titleMl: 'റിംഗ്ടോൺ ശബ്ദം കൂട്ടുക',
      promptEn: 'Make phone ringtone louder',
      promptTa: 'போன் ரிங்டோன் சத்தத்தை அதிகரிக்கவும்',
      promptHi: 'रिंगटोन की आवाज़ तेज़ करें',
      promptKn: 'ಫೋನ್ ರಿಂಗ್‌ಟೋನ್ ಸದ್ದು ಜೋರು ಮಾಡಿ',
      promptTe: 'ఫోన్ రింగ్‌టోన్ సౌండ్ పెంచండి',
      promptMl: 'ഫോൺ റിംഗ്ടോൺ ശബ്ദം കൂട്ടൂ',
      safePractice: true,
    ),
    CurriculumTask(
      id: 'clock.set_alarm',
      tier: CurriculumTier.everydayBasics,
      appLabel: 'Clock',
      titleEn: 'Set morning alarm',
      titleTa: 'காலை அலாரம் வை',
      titleHi: 'सुबह का अलार्म लगाएँ',
      titleKn: 'ಬೆಳಗಿನ ಅಲಾರಂ ಇಡಿ',
      titleTe: 'ఉదయం అలారం పెట్టండి',
      titleMl: 'രാവിലത്തെ അലാറം വെക്കുക',
      promptEn: 'Set an alarm for 7 AM',
      promptTa: 'காலை 7 மணிக்கு அலாரம் வைக்கவும்',
      promptHi: 'सुबह 7 बजे का अलार्म लगाएँ',
      promptKn: 'ಬೆಳಿಗ್ಗೆ 7 ಗಂಟೆಗೆ ಅಲಾರಂ ಇಡಿ',
      promptTe: 'ఉదయం 7 గంటలకు అలారం పెట్టండి',
      promptMl: 'രാവിലെ 7 മണിക്ക് അലാറം വെക്കൂ',
      safePractice: false,
    ),
    CurriculumTask(
      id: 'contacts.save_number',
      tier: CurriculumTier.familyMedia,
      appLabel: 'Contacts',
      titleEn: 'Save a new number',
      titleTa: 'புதிய எண் சேமிக்கவும்',
      titleHi: 'नया नंबर सेव करें',
      titleKn: 'ಹೊಸ ನಂಬರ್ ಉಳಿಸಿ',
      titleTe: 'కొత్త నంబర్ సేవ్ చేయండి',
      titleMl: 'പുതിയ നമ്പർ സേവ് ചെയ്യുക',
      promptEn: 'Save a new contact number',
      promptTa: 'புதிய தொடர்பு எண்ணைச் சேமிக்கவும்',
      promptHi: 'नया संपर्क नंबर सेव करें',
      promptKn: 'ಹೊಸ ಸಂಪರ್ಕ ನಂಬರ್ ಉಳಿಸಿ',
      promptTe: 'కొత్త కాంటాక్ట్ నంబర్ సేవ్ చేయండి',
      promptMl: 'പുതിയ കോൺടാക്റ്റ് നമ്പർ സേവ് ചെയ്യൂ',
      safePractice: false,
    ),
    CurriculumTask(
      id: 'phone.call_contact',
      tier: CurriculumTier.familyMedia,
      appLabel: 'Phone',
      titleEn: 'Call a family member',
      titleTa: 'குடும்பத்திற்கு அழைப்பு',
      titleHi: 'परिवार को कॉल करें',
      titleKn: 'ಕುಟುಂಬದವರಿಗೆ ಕರೆ ಮಾಡಿ',
      titleTe: 'కుటుంబ సభ్యులకు కాల్ చేయండి',
      titleMl: 'കുടുംബാംഗത്തെ വിളിക്കുക',
      promptEn: 'Call a saved contact',
      promptTa: 'சேமித்த எண்ணுக்கு கால் செய்யவும்',
      promptHi: 'सेव किए नंबर पर कॉल करें',
      promptKn: 'ಉಳಿಸಿದ ನಂಬರ್‌ಗೆ ಕರೆ ಮಾಡಿ',
      promptTe: 'సేవ్ చేసిన నంబర్‌కు కాల్ చేయండి',
      promptMl: 'സേവ് ചെയ്ത നമ്പറിലേക്ക് വിളിക്കൂ',
      safePractice: false,
    ),
    CurriculumTask(
      id: 'wa.font_size',
      tier: CurriculumTier.familyMedia,
      appLabel: 'WhatsApp',
      titleEn: 'Bigger WhatsApp text',
      titleTa: 'WhatsApp எழுத்துப் பெரிதாக்கு',
      titleHi: 'WhatsApp का टेक्स्ट बड़ा करें',
      titleKn: 'WhatsApp ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಿ',
      titleTe: 'WhatsApp అక్షరాలు పెద్దవి చేయండి',
      titleMl: 'WhatsApp അക്ഷരം വലുതാക്കുക',
      promptEn: 'Make WhatsApp font size large',
      promptTa: 'WhatsApp எழுத்தை பெரிதாக்கவும்',
      promptHi: 'WhatsApp का फ़ॉन्ट बड़ा करें',
      promptKn: 'WhatsApp ಫಾಂಟ್ ದೊಡ್ಡದು ಮಾಡಿ',
      promptTe: 'WhatsApp ఫాంట్ పెద్దది చేయండి',
      promptMl: 'WhatsApp ഫോണ്ട് വലുതാക്കൂ',
      safePractice: true,
    ),
    CurriculumTask(
      id: 'wa.voice_message',
      tier: CurriculumTier.familyMedia,
      appLabel: 'WhatsApp',
      titleEn: 'Send voice message',
      titleTa: 'குரல் செய்தி அனுப்பு',
      titleHi: 'आवाज़ संदेश भेजें',
      titleKn: 'ಧ್ವನಿ ಸಂದೇಶ ಕಳುಹಿಸಿ',
      titleTe: 'వాయిస్ మెసేజ్ పంపండి',
      titleMl: 'ശബ്ദ സന്ദേശം അയക്കുക',
      promptEn: 'Send a voice message on WhatsApp',
      promptTa: 'WhatsApp-ல் குரல் செய்தி அனுப்பவும்',
      promptHi: 'WhatsApp पर वॉइस मैसेज भेजें',
      promptKn: 'WhatsApp ನಲ್ಲಿ ವಾಯ್ಸ್ ಮೆಸೇಜ್ ಕಳುಹಿಸಿ',
      promptTe: 'WhatsApp లో వాయిస్ మెసేజ్ పంపండి',
      promptMl: 'WhatsApp-ൽ വോയ്സ് മെസേജ് അയക്കൂ',
      safePractice: false,
    ),
    CurriculumTask(
      id: 'wa.video_call',
      tier: CurriculumTier.familyMedia,
      appLabel: 'WhatsApp',
      titleEn: 'WhatsApp video call',
      titleTa: 'WhatsApp வீடியோ கால்',
      titleHi: 'WhatsApp वीडियो कॉल',
      titleKn: 'WhatsApp ವಿಡಿಯೋ ಕರೆ',
      titleTe: 'WhatsApp వీడియో కాల్',
      titleMl: 'WhatsApp വീഡിയോ കോൾ',
      promptEn: 'Make a WhatsApp video call',
      promptTa: 'WhatsApp-ல் வீடியோ கால் செய்யவும்',
      promptHi: 'WhatsApp पर वीडियो कॉल करें',
      promptKn: 'WhatsApp ನಲ್ಲಿ ವಿಡಿಯೋ ಕರೆ ಮಾಡಿ',
      promptTe: 'WhatsApp లో వీడియో కాల్ చేయండి',
      promptMl: 'WhatsApp-ൽ വീഡിയോ കോൾ ചെയ്യൂ',
      safePractice: false,
    ),
    CurriculumTask(
      id: 'photos.share_to_whatsapp',
      tier: CurriculumTier.familyMedia,
      appLabel: 'Photos',
      titleEn: 'Share photo to WhatsApp',
      titleTa: 'படத்தை WhatsApp-ல் அனுப்பு',
      titleHi: 'फ़ोटो WhatsApp पर भेजें',
      titleKn: 'ಫೋಟೋ WhatsApp ಗೆ ಕಳುಹಿಸಿ',
      titleTe: 'ఫోటో WhatsApp లో పంపండి',
      titleMl: 'ഫോട്ടോ WhatsApp-ൽ അയക്കുക',
      promptEn: 'Share a photo from Gallery to WhatsApp',
      promptTa: 'கேலரியில் இருந்து புகைப்படம் WhatsApp-ல் அனுப்பவும்',
      promptHi: 'गैलरी से फ़ोटो WhatsApp पर भेजें',
      promptKn: 'ಗ್ಯಾಲರಿಯಿಂದ ಫೋಟೋ WhatsApp ಗೆ ಕಳುಹಿಸಿ',
      promptTe: 'గ్యాలరీ నుండి ఫోటో WhatsApp లో పంపండి',
      promptMl: 'ഗാലറിയിൽ നിന്ന് ഫോട്ടോ WhatsApp-ൽ അയക്കൂ',
      safePractice: false,
    ),
    CurriculumTask(
      id: 'yt.captions',
      tier: CurriculumTier.familyMedia,
      appLabel: 'YouTube',
      titleEn: 'Turn on YouTube captions',
      titleTa: 'YouTube எழுத்து விளக்கம்',
      titleHi: 'YouTube कैप्शन चालू करें',
      titleKn: 'YouTube ಕ್ಯಾಪ್ಶನ್ ಆನ್ ಮಾಡಿ',
      titleTe: 'YouTube క్యాప్షన్లు ఆన్ చేయండి',
      titleMl: 'YouTube ക്യാപ്ഷൻ ഓൺ ചെയ്യുക',
      promptEn: 'Turn on captions on YouTube',
      promptTa: 'YouTube வீடியோவில் captions இயக்கவும்',
      promptHi: 'YouTube वीडियो में कैप्शन चालू करें',
      promptKn: 'YouTube ವಿಡಿಯೋದಲ್ಲಿ ಕ್ಯಾಪ್ಶನ್ ಆನ್ ಮಾಡಿ',
      promptTe: 'YouTube వీడియోలో క్యాప్షన్లు ఆన్ చేయండి',
      promptMl: 'YouTube വീഡിയോയിൽ ക്യാപ്ഷൻ ഓൺ ചെയ്യൂ',
      safePractice: true,
    ),
    CurriculumTask(
      id: 'wa.block_contact',
      tier: CurriculumTier.stayingSafe,
      appLabel: 'WhatsApp',
      titleEn: 'Block suspicious caller',
      titleTa: 'சந்தேக எண்ணை Block செய்',
      titleHi: 'संदिग्ध नंबर ब्लॉक करें',
      titleKn: 'ಅನುಮಾನದ ನಂಬರ್ ಬ್ಲಾಕ್ ಮಾಡಿ',
      titleTe: 'అనుమానాస్పద నంబర్ బ్లాక్ చేయండి',
      titleMl: 'സംശയമുള്ള നമ്പർ ബ്ലോക്ക് ചെയ്യുക',
      promptEn: 'Block an unknown contact on WhatsApp',
      promptTa: 'WhatsApp-ல் தெரியாத எண்ணை Block செய்யவும்',
      promptHi: 'WhatsApp पर अनजान नंबर ब्लॉक करें',
      promptKn: 'WhatsApp ನಲ್ಲಿ ಗೊತ್ತಿಲ್ಲದ ನಂಬರ್ ಬ್ಲಾಕ್ ಮಾಡಿ',
      promptTe: 'WhatsApp లో తెలియని నంబర్ బ్లాక్ చేయండి',
      promptMl: 'WhatsApp-ൽ അറിയാത്ത നമ്പർ ബ്ലോക്ക് ചെയ്യൂ',
      safePractice: false,
    ),
    CurriculumTask(
      id: 'sys.app_notifications_off',
      tier: CurriculumTier.stayingSafe,
      appLabel: 'Settings',
      titleEn: 'Stop noisy notifications',
      titleTa: 'தொந்தரவு அறிவிப்புகளை நிறுத்து',
      titleHi: 'परेशान करने वाले नोटिफिकेशन बंद करें',
      titleKn: 'ತೊಂದರೆ ಕೊಡುವ ನೋಟಿಫಿಕೇಶನ್ ನಿಲ್ಲಿಸಿ',
      titleTe: 'ఇబ్బంది పెట్టే నోటిఫికేషన్లు ఆపండి',
      titleMl: 'ശല്യപ്പെടുത്തുന്ന നോട്ടിഫിക്കേഷൻ നിർത്തുക',
      promptEn: 'Turn off notifications for an app',
      promptTa: 'ஒரு செயலியின் notification-ஐ நிறுத்தவும்',
      promptHi: 'किसी ऐप के नोटिफिकेशन बंद करें',
      promptKn: 'ಒಂದು ಆಪ್‌ನ ನೋಟಿಫಿಕೇಶನ್ ಆಫ್ ಮಾಡಿ',
      promptTe: 'ఒక యాప్ నోటిఫికేషన్లు ఆఫ్ చేయండి',
      promptMl: 'ഒരു ആപ്പിന്റെ നോട്ടിഫിക്കേഷൻ ഓഫ് ചെയ്യൂ',
      safePractice: true,
    ),
  ];

  static List<CurriculumTask> byTier(CurriculumTier tier) =>
      items.where((e) => e.tier == tier).toList(growable: false);
}

/// Skills practiced = finished with a verified result on the phone (U14, fixes B-08).
/// The old key recorded mere taps, so it is ignored.
class CurriculumMasteryStore {
  static const _key = 'saarthi_curriculum_verified_ids';

  static Future<Set<String>> loadCompletedIds() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return (prefs.getStringList(_key) ?? const []).toSet();
    } catch (_) {
      return <String>{};
    }
  }

  /// Adds ids that the phone's task log reports as VERIFIED; returns the full practiced set.
  static Future<Set<String>> addVerified(Set<String> ids) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final current = (prefs.getStringList(_key) ?? const []).toSet()..addAll(ids);
      await prefs.setStringList(_key, current.toList());
      return current;
    } catch (_) {
      return ids;
    }
  }
}
