import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/features/onboarding/onboarding_consent_step.dart';
import 'package:saarthi/features/onboarding/onboarding_screen.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const hostChannel = MethodChannel('ai.saarthi/host');
  MethodCall? capturedCall;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    SettingsStore.current.value = const SaarthiSettings();
    capturedCall = null;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(hostChannel, (call) async {
      capturedCall = call;
      return null;
    });
  });

  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(hostChannel, null);
  });

  testWidgets('OnboardingConsentStep defaults optional toggles OFF and reads aloud', (tester) async {
    var trace = false;
    var vision = false;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: OnboardingConsentStep(
            lang: AppLanguage.en,
            consentTrace: trace,
            visualFallback: vision,
            onTraceChanged: (v) => trace = v,
            onVisualFallbackChanged: (v) => vision = v,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.textContaining('Your Privacy & Safety'), findsOneWidget);
    expect(find.textContaining('hidden on your phone'), findsOneWidget);
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('consent_trace_switch'))).value, isFalse);
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('consent_vision_switch'))).value, isFalse);

    await tester.tap(find.byKey(const Key('consent_read_aloud_btn')));
    await tester.pumpAndSettle();
    expect(capturedCall?.method, 'speak');
  });

  testWidgets('OnboardingScreen folds consent as its final step without pushing a new route',
      (tester) async {
    appLanguage.value = AppLanguage.en;
    await tester.pumpWidget(
      MaterialApp(
        routes: {
          '/home': (_) => const Scaffold(body: Text('HOME_ROUTE')),
        },
        home: const OnboardingScreen(),
      ),
    );
    await tester.pumpAndSettle();

    // Step 0: agree, Steps 1-4: 'Skip for now', Step 5: 'Continue' -> inline consent step.
    await tester.tap(find.byType(FilledButton));
    await tester.pumpAndSettle();
    for (var i = 0; i < 4; i++) {
      await tester.tap(find.text('Skip for now'));
      await tester.pumpAndSettle();
    }
    await tester.tap(find.text('Continue'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('onboarding_consent_step')), findsOneWidget);
    expect(find.byType(OnboardingScreen), findsOneWidget);

    await tester.tap(find.byKey(const Key('consent_vision_switch')));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('consent_agree_btn')));
    await tester.tap(find.byKey(const Key('consent_agree_btn')));
    await tester.pumpAndSettle();

    expect(find.text('HOME_ROUTE'), findsOneWidget);
    expect(SettingsStore.current.value.smartSight, isTrue);
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool('settings_smart_sight'), isTrue);
    expect(prefs.getBool(kOnboardingDoneKey), isTrue);
    SettingsStore.current.value = const SaarthiSettings();
  });
}
