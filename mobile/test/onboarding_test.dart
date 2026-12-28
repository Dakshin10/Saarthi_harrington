import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/conversation_language.dart';
import 'package:saarthi/features/onboarding/onboarding_screen.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    conversationLanguage.value = AppLanguage.en;
  });

  group('OnboardingScreen single-language & language selector', () {
    testWidgets('shows one language only: the app language', (tester) async {
      await tester.pumpWidget(
        MaterialApp(home: OnboardingScreen(speak: (_, __) async {})),
      );
      await tester.pumpAndSettle();
      expect(find.text('Welcome to Saarthi'), findsOneWidget);
      expect(find.text('சாரதிக்கு வரவேற்பு'), findsNothing);

      appLanguage.value = AppLanguage.ta;
      await tester.pumpAndSettle();
      expect(find.text('சாரதிக்கு வரவேற்பு'), findsOneWidget);
      expect(find.text('Welcome to Saarthi'), findsNothing);
    });

    testWidgets('tapping agree advances to step 2', (tester) async {
      await tester.pumpWidget(
        MaterialApp(home: OnboardingScreen(speak: (_, __) async {})),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('I agree, continue'));
      await tester.tap(find.text('I agree, continue'));
      await tester.pumpAndSettle();

      expect(find.text('Enable Accessibility'), findsOneWidget);
    });

    testWidgets('screens follow the app language, the spoken line the speaking language', (tester) async {
      appLanguage.value = AppLanguage.en;
      conversationLanguage.value = AppLanguage.ta;
      final spoken = <(String, String)>[];
      await tester.pumpWidget(
        MaterialApp(home: OnboardingScreen(speak: (t, l) async => spoken.add((t, l)))),
      );
      await tester.pumpAndSettle();
      expect(find.text('Welcome to Saarthi'), findsOneWidget);
      expect(spoken.single.$2, 'ta');
      expect(spoken.single.$1, startsWith('வணக்கம்'));
      conversationLanguage.value = AppLanguage.en;
    });

    // B-09 (U21a): "Not now" used to do nothing. It now opens Home in limited mode; onboarding is
    // not marked done, so it comes back next launch (Home shows its "Setup needed" card meanwhile).
    testWidgets('not-now opens Home without finishing onboarding', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          routes: {'/home': (_) => const Scaffold(body: Text('HOME_ROUTE'))},
          home: OnboardingScreen(speak: (_, __) async {}),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Not now'));
      await tester.pumpAndSettle();

      expect(find.text('HOME_ROUTE'), findsOneWidget);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getBool(kOnboardingDoneKey), isNot(true));
    });
  });

  group('opened again after setup was finished', () {
    var connected = false;

    setUp(() {
      connected = false;
      SharedPreferences.setMockInitialValues({kOnboardingDoneKey: true});
      final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(const MethodChannel('ai.saarthi/host'), (call) async {
        if (call.method == 'getPermissionsStatus') return {'accessibility': connected, 'overlay': true};
        return null;
      });
      messenger.setMockMethodCallHandler(
        const MethodChannel('flutter.baseflow.com/permissions/methods'),
        (call) async => 1, // granted
      );
      addTearDown(() {
        messenger.setMockMethodCallHandler(const MethodChannel('ai.saarthi/host'), null);
        messenger.setMockMethodCallHandler(const MethodChannel('flutter.baseflow.com/permissions/methods'), null);
      });
    });

    Future<void> open(WidgetTester tester) => tester.pumpWidget(MaterialApp(
          routes: {'/home': (_) => const Scaffold(body: Text('HOME_ROUTE'))},
          home: OnboardingScreen(speak: (_, __) async {}),
        ));

    // A widget tap starts the app before Android has connected the accessibility service.
    testWidgets('goes home without showing setup when accessibility connects a moment later', (tester) async {
      await open(tester);
      await tester.pump(const Duration(seconds: 1));
      expect(find.text('Enable Accessibility'), findsNothing);
      connected = true;
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pumpAndSettle();
      expect(find.text('HOME_ROUTE'), findsOneWidget);
    });

    testWidgets('shows the step when it is really off, and goes home once it is on', (tester) async {
      await open(tester);
      for (var i = 0; i < 6; i++) {
        await tester.pump(const Duration(milliseconds: 500));
      }
      expect(find.text('Enable Accessibility'), findsOneWidget);
      connected = true;
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pumpAndSettle();
      expect(find.text('HOME_ROUTE'), findsOneWidget);
    });
  });
}
