import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/cloud_vision_consent.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';

/// Consent step rendered inline inside [OnboardingScreen].
/// Preserves the exact plain-language copy, Read Aloud button, and the OFF-by-default tracing toggle. What vision
/// sends is stated in full, because agreeing here is the only time Saarthi asks.
class OnboardingConsentStep extends StatelessWidget {
  const OnboardingConsentStep({
    super.key,
    required this.lang,
    required this.consentTrace,
    required this.onTraceChanged,
  });

  final AppLanguage lang;
  final bool consentTrace;
  final ValueChanged<bool> onTraceChanged;

  static String title(AppLanguage lang) => pickLang(
        lang,
        en: 'Your Privacy & Safety',
        ta: 'உங்கள் தனியுரிமை & பாதுகாப்பு',
        hi: 'आपकी गोपनीयता और सुरक्षा',
        kn: 'ನಿಮ್ಮ ಗೌಪ್ಯತೆ ಮತ್ತು ಸುರಕ್ಷತೆ',
        te: 'మీ గోప్యత & భద్రత',
        ml: 'നിങ്ങളുടെ സ്വകാര്യതയും സുരക്ഷയും',
      );

  static String summaryBody(AppLanguage lang) => pickLang(
        lang,
        en: 'Saarthi reads screen button names to draw a golden box and guide you. '
            'Phone numbers, OTPs, bank details, and passwords are hidden on your phone before anything goes to our cloud.',
        ta: 'திரையில் உள்ள பொத்தான்களைப் படித்து தங்கப் பெட்டி காட்ட சாரதி உதவுகிறது. '
            'போன் எண், OTP, வங்கி விவரங்கள், கடவுச்சொல் ஆகியவை உங்கள் போனிலேயே மறைக்கப்படும்.',
        hi: 'सारथी आपको सुनहरा बॉक्स दिखाकर सिखाने के लिए स्क्रीन के बटन पढ़ता है। '
            'फ़ोन नंबर, OTP, बैंक और पासवर्ड आपके फ़ोन पर ही छुपा दिए जाते हैं।',
        kn: 'ಸಾರಥಿ ಚಿನ್ನದ ಬಣ್ಣದ ಪೆಟ್ಟಿಗೆ ತೋರಿಸಿ ದಾರಿ ತೋರಿಸಲು ಸ್ಕ್ರೀನ್‌ನ ಬಟನ್ ಹೆಸರುಗಳನ್ನು ಓದುತ್ತದೆ. '
            'ಫೋನ್ ನಂಬರ್, OTP, ಬ್ಯಾಂಕ್ ವಿವರಗಳು ಮತ್ತು ಪಾಸ್‌ವರ್ಡ್‌ಗಳನ್ನು ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲೇ ಮರೆಮಾಡಲಾಗುತ್ತದೆ.',
        te: 'బంగారు రంగు పెట్టె చూపించి దారి చూపడానికి సారథి స్క్రీన్‌లోని బటన్ పేర్లను చదువుతుంది. '
            'ఫోన్ నంబర్లు, OTP, బ్యాంక్ వివరాలు, పాస్‌వర్డ్‌లు మీ ఫోన్‌లోనే దాచబడతాయి.',
        ml: 'സ്വർണ്ണ നിറമുള്ള കള്ളി കാണിച്ച് വഴികാട്ടാൻ സാരഥി സ്ക്രീനിലെ ബട്ടൺ പേരുകൾ വായിക്കുന്നു. '
            'ഫോൺ നമ്പറുകൾ, OTP, ബാങ്ക് വിവരങ്ങൾ, പാസ്‌വേഡുകൾ എന്നിവ നിങ്ങളുടെ ഫോണിൽ തന്നെ മറയ്ക്കും.',
      );

  static String agreeLabel(AppLanguage lang) => pickLang(
        lang,
        en: 'I Understand & Agree',
        ta: 'புரிந்தது, சம்மதிக்கிறேன்',
        hi: 'मैं समझ गया और सहमत हूँ',
        kn: 'ಅರ್ಥವಾಯಿತು, ಒಪ್ಪುತ್ತೇನೆ',
        te: 'అర్థమైంది, అంగీకరిస్తున్నాను',
        ml: 'മനസ്സിലായി, സമ്മതിക്കുന്നു',
      );

  String _traceLabel(AppLanguage lang) => pickLang(
        lang,
        en: 'Help improve guides (optional, off by default)',
        ta: 'வழிகாட்டியை மேம்படுத்த உதவு (விருப்பம், இயல்பாக அணைவு)',
        hi: 'गाइड बेहतर बनाने में मदद करें (वैकल्पिक, डिफ़ॉल्ट बंद)',
        kn: 'ಗೈಡ್‌ಗಳನ್ನು ಉತ್ತಮಗೊಳಿಸಲು ಸಹಾಯ ಮಾಡಿ (ಐಚ್ಛಿಕ, ಸಾಮಾನ್ಯವಾಗಿ ಆಫ್)',
        te: 'గైడ్‌లను మెరుగుపరచడంలో సహాయం చేయండి (ఐచ్ఛికం, సాధారణంగా ఆఫ్)',
        ml: 'ഗൈഡുകൾ മെച്ചപ്പെടുത്താൻ സഹായിക്കൂ (ഓപ്ഷണൽ, സാധാരണ ഓഫ്)',
      );

  String _readAloudLabel(AppLanguage lang) => pickLang(
        lang,
        en: 'Read Aloud',
        ta: 'உரக்கப் படி',
        hi: 'ज़ोर से पढ़ें',
        kn: 'ಜೋರಾಗಿ ಓದಿ',
        te: 'గట్టిగా చదవండి',
        ml: 'ഉറക്കെ വായിക്കൂ',
      );

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Column(
      key: const Key('onboarding_consent_step'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          title(lang),
          style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w700, height: 1.2),
        ),
        const SizedBox(height: SaarthiSpace.md),
        Text(
          summaryBody(lang),
          style: TextStyle(fontSize: SaarthiType.body, height: 1.45, color: p.ink),
        ),
        const SizedBox(height: SaarthiSpace.md),
        OutlinedButton.icon(
          key: const Key('consent_read_aloud_btn'),
          onPressed: () => SaarthiBridge.speak('${title(lang)}. ${summaryBody(lang)} ${CloudVisionDisclosure.body(lang)}', lang.code),
          icon: const Icon(Icons.volume_up_rounded),
          label: Text(_readAloudLabel(lang), style: const TextStyle(fontSize: SaarthiType.label)),
        ),
        const SizedBox(height: SaarthiSpace.md),
        SwitchListTile(
          key: const Key('consent_trace_switch'),
          value: consentTrace,
          onChanged: onTraceChanged,
          title: Text(_traceLabel(lang), style: TextStyle(fontSize: SaarthiType.body, color: p.ink)),
        ),
        const SizedBox(height: SaarthiSpace.md),
        // Vision is part of Saarthi, so there is nothing to switch here: this says what it sends.
        Container(
          key: const Key('consent_vision_notice'),
          padding: const EdgeInsets.all(SaarthiSpace.md),
          decoration: BoxDecoration(
            color: p.card,
            borderRadius: BorderRadius.circular(SaarthiSpace.md),
          ),
          child: Text(
            CloudVisionDisclosure.body(lang),
            style: TextStyle(fontSize: SaarthiType.body, height: 1.45, color: p.ink),
          ),
        ),
      ],
    );
  }
}
