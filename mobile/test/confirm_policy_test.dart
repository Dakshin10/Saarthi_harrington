import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/features/confirm/confirm_policy.dart';

GuidancePlan plan({
  String? app = 'com.whatsapp',
  bool grounded = true,
  bool live = false,
  bool serverConfirm = false,
  bool? needsConfirmation,
  String? understoodText,
  double? confidence,
  String? goal = 'Send a WhatsApp message',
  int steps = 3,
  bool launch = true,
}) =>
    GuidancePlan(
      replyText: 'ok',
      appPackage: app,
      steps: List.generate(steps, (i) => GuidanceStepItem(caption: 'Tap $i', speechText: 'Tap $i', labels: ['T$i'])),
      isGroundedPlan: grounded,
      isLiveAgent: live,
      serverConfirmRequested: serverConfirm,
      needsConfirmation: needsConfirmation,
      understoodText: understoodText,
      confidence: confidence,
      goal: goal,
      launchTargetOnStart: launch,
    );

void main() {
  group('ConfirmPolicy (U6 thresholds)', () {
    const policy = ConfirmPolicy();

    test('skips unambiguous, grounded, low-risk plans', () {
      expect(policy.decide(plan(), utterance: 'send a whatsapp message').confirm, isFalse);
    });

    test('confirms when confidence is below the configurable threshold', () {
      expect(policy.decide(plan(confidence: 0.6), utterance: 'x').reason, ConfirmReason.lowConfidence);
      expect(policy.decide(plan(confidence: 0.9), utterance: 'x').confirm, isFalse);
      expect(const ConfirmPolicy(minConfidence: 0.95).decide(plan(confidence: 0.9), utterance: 'x').confirm, isTrue);
      expect(const ConfirmPolicy(minConfidence: 0.5).decide(plan(confidence: 0.6), utterance: 'x').confirm, isFalse);
    });

    test('confirms when the target app is unknown (ambiguous)', () {
      expect(policy.decide(plan(app: null), utterance: 'open it').reason, ConfirmReason.ambiguousApp);
    });

    test('skips live-agent plans for a known app (the normal path; each step is verified on screen)', () {
      expect(policy.decide(plan(grounded: false, live: true), utterance: 'x').reason, ConfirmReason.none);
    });

    test('confirms when the server asks, or for risky actions in any language', () {
      expect(policy.decide(plan(serverConfirm: true), utterance: 'x').reason, ConfirmReason.serverRequested);
      for (final u in ['delete my photos', 'uninstall app', 'फ़ोटो डिलीट करो', 'புகைப்படத்தை நீக்கு', 'reset phone',
          'ಫೋಟೋ ಅಳಿಸಿ', 'ఫోటో తొలగించు', 'ഫോട്ടോ ഡിലീറ്റ് ചെയ്യൂ']) {
        expect(policy.decide(plan(), utterance: u).reason, ConfirmReason.riskyAction, reason: u);
      }
    });

    test('user setting can force confirmation; empty plans never confirm', () {
      expect(const ConfirmPolicy(alwaysConfirm: true).decide(plan(), utterance: 'x').reason, ConfirmReason.userSetting);
      expect(policy.decide(plan(steps: 0), utterance: 'x').confirm, isFalse);
    });

    test('honors server needsConfirmation with alwaysConfirm and risky priority', () {
      expect(policy.decide(plan(needsConfirmation: false, app: null, confidence: 0.5), utterance: 'x').confirm, isFalse);
      expect(policy.decide(plan(needsConfirmation: true), utterance: 'x').reason, ConfirmReason.serverRequested);
      expect(
        policy.decide(plan(needsConfirmation: false), utterance: 'delete my account').reason,
        ConfirmReason.riskyAction,
      );
      expect(
        const ConfirmPolicy(alwaysConfirm: true).decide(plan(needsConfirmation: false), utterance: 'x').reason,
        ConfirmReason.userSetting,
      );
    });
  });

  group('parseYesNo', () {
    test('understands EN / HI / TA / KN / TE / ML yes and no', () {
      for (final y in ['yes', 'Yes please', 'ok', 'haan', 'हाँ', 'हां जी', 'ठीक है', 'ஆம்', 'சரி', 'ஆமாம்',
          'ಹೌದು', 'ಸರಿ', 'అవును', 'సరే', 'അതെ', 'ശരി']) {
        expect(parseYesNo(y), YesNo.yes, reason: y);
      }
      for (final n in ['no', 'nope', 'cancel', 'नहीं', 'ना', 'இல்லை', 'வேண்டாம்', 'change it',
          'ಇಲ್ಲ', 'ಬೇಡ', 'వద్దు', 'కాదు', 'ഇല്ല', 'വേണ്ട']) {
        expect(parseYesNo(n), YesNo.no, reason: n);
      }
      expect(parseYesNo('No, in the phone'), YesNo.unclear);
      expect(parseYesNo('No, make it smaller'), YesNo.unclear);
      expect(parseYesNo('send a message to amma'), YesNo.unclear);
      expect(parseYesNo(null), YesNo.unclear);
    });
  });

}
