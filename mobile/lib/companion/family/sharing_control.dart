import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/conversation_language.dart';
import '../../core/backend_api.dart';
import '../../core/saarthi_bridge.dart';
import '../companion_bridge.dart';

/// "Stop sharing with my family": by voice or from Settings, always after a spoken confirmation.
///
/// Order matters: the phone stops sharing first (consent OFF, nothing more is sent), then the
/// server purges the household (reminders, events, family tasks, caregiver token), then the
/// phone forgets the family link. A server that cannot be reached does not undo the local OFF.
class SharingControl {
  SharingControl({
    required this.confirm,
    required this.setConsentOff,
    required this.revokeServer,
    required this.clearLocal,
    required this.say,
  });

  /// Asks the senior (spoken line + yes/no); true only on an explicit yes.
  final Future<bool> Function() confirm;
  final Future<void> Function(String source) setConsentOff;
  final Future<bool> Function() revokeServer;
  final Future<void> Function() clearLocal;
  final Future<void> Function(String key) say;

  static final List<RegExp> _stopPhrases = [
    RegExp(r'\bstop\s+shar(e|ing)\b.*\bfamily\b', caseSensitive: false),
    RegExp(r"\bdon'?t\s+share\b.*\bfamily\b", caseSensitive: false),
    RegExp(r'குடும்ப.*(பகிர்வதை|பகிர).*(நிறுத்து|வேண்டாம்)'),
    RegExp(r'परिवार.*(साझा|शेयर).*(बंद|मत|रोको)'),
    RegExp(r'ಕುಟುಂಬ.*(ಹಂಚಿ|ಶೇರ್).*(ನಿಲ್ಲಿಸ|ಬೇಡ)'),
    RegExp(r'కుటుంబ.*(పంచుకో|షేర్).*(ఆప|వద్దు)'),
    RegExp(r'കുടുംബ.*(പങ്കിട|ഷെയർ).*(നിർത്ത|വേണ്ട)'),
  ];

  /// Consents that "stop sharing with my family" turns OFF. Emergency sharing goes too, so no
  /// red-flag alert reaches the family after the senior said stop (owner decision 8).
  static const List<String> consentsOffOnStop = [
    'share_with_family',
    'emergency_sharing',
    'memory_family_share',
  ];

  static bool isStopSharingRequest(String text) => _stopPhrases.any((r) => r.hasMatch(text));

  /// Returns null when the senior said no; otherwise whether the server purge succeeded.
  Future<bool?> stopSharing({required String source}) async {
    if (!await confirm()) return null;
    await setConsentOff(source);
    final purged = await revokeServer();
    await clearLocal();
    await say('family.share.stopped');
    return purged;
  }
}

/// Spoken + on-screen yes/no for stopping family sharing.
Future<bool> confirmStopSharingDialog(BuildContext context, Future<void> Function(String key) say) async {
  final lang = appLanguage.value;
  final speaking = say('family.share.stop.confirm');
  final yes = await showDialog<bool>(
    context: context,
    barrierDismissible: false,
    builder: (ctx) => AlertDialog(
      key: const Key('stop_sharing_dialog'),
      title: Text(pickLang(lang, en: 'Stop sharing with family?', ta: 'குடும்பத்துடன் பகிர்வதை நிறுத்தவா?', hi: 'परिवार के साथ साझा करना बंद करें?', kn: 'ಕುಟುಂಬದೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳುವುದನ್ನು ನಿಲ್ಲಿಸಬೇಕೇ?', te: 'కుటుంబంతో పంచుకోవడం ఆపాలా?', ml: 'കുടുംബവുമായി പങ്കിടുന്നത് നിർത്തണോ?')),
      content: Text(pickLang(
        lang,
        en: 'Your family will no longer see your reminders, alerts or lessons.',
        ta: 'உங்கள் நினைவூட்டல்கள், எச்சரிக்கைகள், பாடங்களை உங்கள் குடும்பம் இனி பார்க்காது.',
        hi: 'आपका परिवार अब आपके रिमाइंडर, चेतावनियाँ या पाठ नहीं देखेगा।',
        kn: 'ನಿಮ್ಮ ಕುಟುಂಬಕ್ಕೆ ಇನ್ನು ನಿಮ್ಮ ಜ್ಞಾಪನೆಗಳು, ಎಚ್ಚರಿಕೆಗಳು ಅಥವಾ ಪಾಠಗಳು ಕಾಣುವುದಿಲ್ಲ.',
        te: 'మీ కుటుంబానికి ఇకపై మీ రిమైండర్లు, హెచ్చరికలు లేదా పాఠాలు కనిపించవు.',
        ml: 'നിങ്ങളുടെ ഓർമ്മപ്പെടുത്തലുകളും മുന്നറിയിപ്പുകളും പാഠങ്ങളും ഇനി കുടുംബത്തിന് കാണാനാവില്ല.',
      )),
      actions: [
        TextButton(
          key: const Key('stop_sharing_no'),
          onPressed: () => Navigator.of(ctx).pop(false),
          child: Text(pickLang(lang, en: 'No, keep sharing', ta: 'வேண்டாம், பகிரட்டும்', hi: 'नहीं, साझा रखें', kn: 'ಬೇಡ, ಹಂಚಿಕೊಳ್ಳುತ್ತಿರಲಿ', te: 'వద్దు, పంచుకుంటూ ఉండండి', ml: 'വേണ്ട, പങ്കിടൽ തുടരട്ടെ')),
        ),
        FilledButton(
          key: const Key('stop_sharing_yes'),
          onPressed: () => Navigator.of(ctx).pop(true),
          child: Text(pickLang(lang, en: 'Yes, stop', ta: 'ஆம், நிறுத்து', hi: 'हाँ, बंद करें', kn: 'ಹೌದು, ನಿಲ್ಲಿಸಿ', te: 'అవును, ఆపండి', ml: 'ശരി, നിർത്തൂ')),
        ),
      ],
    ),
  );
  await speaking;
  return yes == true;
}

/// The real control: native consent store, server revoke, family link on the phone.
SharingControl liveSharingControl(BuildContext context) {
  Future<void> say(String key) async {
    final code = conversationLanguage.value.code;
    final text = await CompanionBridge.getLine(key, code);
    if (text != null) await SaarthiBridge.speak(text, code);
  }

  return SharingControl(
    confirm: () => confirmStopSharingDialog(context, say),
    setConsentOff: (source) async {
      for (final key in SharingControl.consentsOffOnStop) {
        await CompanionBridge.setConsent(key, false, source: source);
      }
    },
    revokeServer: () => SaarthiBackendApi.shared.familyLink().revoke(),
    clearLocal: CompanionBridge.clearFamilyLink,
    say: say,
  );
}
