import '../../core/backend_api.dart';

/// Why the Confirm screen is (or is not) shown. See docs/GUIDANCE_CYCLE.md (state 3).
enum ConfirmReason { none, userSetting, serverRequested, riskyAction, ambiguousApp, lowConfidence }

class ConfirmDecision {
  const ConfirmDecision(this.reason);
  final ConfirmReason reason;
  bool get confirm => reason != ConfirmReason.none;
}

/// U6: skip confirmation for unambiguous, low-risk, recipe-grounded requests; confirm when the
/// target app or action is ambiguous, the intent confidence is low, or the action is risky.
/// [minConfidence] is configurable (default 0.75).
class ConfirmPolicy {
  const ConfirmPolicy({this.minConfidence = 0.75, this.alwaysConfirm = false});

  final double minConfidence;

  /// "Confirm before starting" user setting.
  final bool alwaysConfirm;

  /// Words that signal a destructive or sensitive action (EN / HI / TA / KN / TE / ML). Money, OTP and password
  /// tasks are refused upstream by the safety guard; this only adds a confirmation step.
  static const _risky = [
    'delete', 'remove', 'erase', 'reset', 'uninstall', 'block', 'clear', 'format', 'sign out', 'log out', 'logout',
    'डिलीट', 'हटा', 'मिटा', 'रीसेट', 'अनइंस्टॉल', 'ब्लॉक',
    'நீக்கு', 'அழி', 'ரீசெட்', 'பிளாக்',
    'ಅಳಿಸ', 'ಡಿಲೀಟ್', 'ತೆಗೆದುಹಾಕ', 'ರೀಸೆಟ್', 'ಅನ್‌ಇನ್‌ಸ್ಟಾಲ್', 'ಬ್ಲಾಕ್',
    'తొలగించ', 'డిలీట్', 'రీసెట్', 'అన్‌ఇన్‌స్టాల్', 'బ్లాక్',
    'ഡിലീറ്റ്', 'നീക്കം', 'മായ്ക്ക', 'റീസെറ്റ്', 'അൺഇൻസ്റ്റാൾ', 'ബ്ലോക്ക്',
  ];

  ConfirmDecision decide(GuidancePlan plan, {required String utterance}) {
    if (plan.steps.isEmpty) return const ConfirmDecision(ConfirmReason.none);
    if (alwaysConfirm) return const ConfirmDecision(ConfirmReason.userSetting);
    final text = '${utterance.toLowerCase()} ${(plan.goal ?? '').toLowerCase()}';
    if (_risky.any(text.contains)) return const ConfirmDecision(ConfirmReason.riskyAction);
    final serverNeedsConfirm = plan.needsConfirmation;
    if (serverNeedsConfirm != null) {
      return ConfirmDecision(
        serverNeedsConfirm ? ConfirmReason.serverRequested : ConfirmReason.none,
      );
    }
    if (plan.serverConfirmRequested) return const ConfirmDecision(ConfirmReason.serverRequested);
    if (plan.appPackage == null && plan.settingsAction == null) {
      return const ConfirmDecision(ConfirmReason.ambiguousApp);
    }
    // Live-agent plans are the normal path: every step is checked against the real screen
    // (PathVerifier), so a known app with no low-confidence signal does not need a confirmation.
    final c = plan.confidence;
    if (c != null && c < minConfidence) return const ConfirmDecision(ConfirmReason.lowConfidence);
    return const ConfirmDecision(ConfirmReason.none);
  }
}

enum YesNo { yes, no, unclear }

/// Spoken yes / no in English, Hindi (Devanagari + romanised), Tamil, Kannada, Telugu and Malayalam.
/// Extra content words ("No, in the phone") return [YesNo.unclear] so callers treat it as a correction.
YesNo parseYesNo(String? said) {
  if (said == null) return YesNo.unclear;
  final tokens = said.toLowerCase().split(RegExp(r'[\s.,!?।,]+')).where((w) => w.isNotEmpty).toList();
  if (tokens.isEmpty) return YesNo.unclear;
  const no = ['no', 'nope', 'cancel', 'change', 'wrong', 'nahi', 'nahin', 'नहीं', 'नही', 'ना', 'இல்லை', 'வேண்டாம்', 'வேணாம்',
    'ಇಲ್ಲ', 'ಬೇಡ', 'కాదు', 'వద్దు', 'లేదు', 'ഇല്ല', 'വേണ്ട', 'അല്ല'];
  const yes = [
    'yes', 'yeah', 'yep', 'ok', 'okay', 'sure', 'correct', 'right', 'haan', 'ha', 'ji',
    'हाँ', 'हां', 'जी', 'ठीक', 'சரி', 'ஆம்', 'ஆமாம்', 'ஆமா',
    'ಹೌದು', 'ಸರಿ', 'అవును', 'ఔను', 'సరే', 'അതെ', 'ശരി', 'ഉവ്വ്',
  ];
  const fillers = {
    'please', 'thanks', 'thank', 'you', 'it', 'that', 'is', 'thats', "that's", 'not', 'hai', 'है', 'हैं', 'ji', 'जी', 'da', 'di', 'anna', 'akka',
  };
  bool matches(String tok, List<String> words) =>
      words.any((w) => tok == w || (w.length > 2 && tok.startsWith(w)));
  final hasNo = tokens.any((t) => matches(t, no));
  final hasYes = tokens.any((t) => matches(t, yes));
  if (!hasNo && !hasYes) return YesNo.unclear;
  final hasExtraWords = tokens.any(
    (t) => !matches(t, no) && !matches(t, yes) && !fillers.contains(t),
  );
  if (hasExtraWords) return YesNo.unclear;
  if (hasNo) return YesNo.no;
  return YesNo.yes;
}
