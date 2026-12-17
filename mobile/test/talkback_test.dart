import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/companion/companion_bridge.dart';
import 'package:saarthi/companion/med/medicines_screen.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/app_theme.dart';
import 'package:saarthi/core/saarthi_fonts.dart';
import 'package:saarthi/features/confirm/confirm_card.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/listening/listening_view.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/onboarding/onboarding_screen.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// U19: TalkBack readiness. Every consolidated screen, in all 6 languages, light and dark,
/// meets Flutter's Android accessibility guidelines: 48 dp tap targets, a spoken label on
/// everything tappable, and WCAG text contrast.
Future<void> _loadFonts() async {
  for (final entry in SaarthiFonts.assets.entries) {
    final loader = FontLoader(entry.key);
    for (final path in entry.value) {
      loader.addFont(rootBundle.load(path));
    }
    await loader.load();
  }
}

final _screens = <String, Widget Function(AppLanguage lang)>{
  'main_ready': (_) => const MainScreen(accessibilityEnabled: true, familyPolling: false),
  'main_setup_needed': (_) => const MainScreen(accessibilityEnabled: false, familyPolling: false),
  'inline_confirm': (lang) => Scaffold(
        body: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: ConfirmCard(
            lang: lang,
            taskText: 'Send a WhatsApp message',
            onYes: () {},
            onNo: () {},
            listenForAnswer: () async => null,
          ),
        ),
      ),
  'medicines': (_) => MedicinesScreen(load: () async => const []),
  'settings': (_) => PreferencesScreen(onSmartSightConsent: (_) async {}),
  'listening': (lang) => Scaffold(
        body: ListeningView(lang: lang, level: ValueNotifier(0.4), transcribing: false, onCancel: () {}, onDone: () {}),
      ),
  'onboarding': (_) => const OnboardingScreen(),
  'onboarding_consent': (_) => const OnboardingScreen(initialStep: 6),
};

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(_loadFonts);

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    ConversationController.shared.reset();
    CompanionBridge.familyConnected.value = false;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async => call.method == 'getTaskOutcomes' ? <dynamic>[] : null,
    );
  });

  for (final screen in _screens.entries) {
    for (final lang in AppLanguage.values) {
      for (final theme in const ['light', 'dark']) {
        testWidgets('${screen.key} ${lang.name} $theme meets Android a11y guidelines', (tester) async {
          appLanguage.value = lang;
          final handle = tester.ensureSemantics();
          tester.view.physicalSize = const Size(390, 844) * 3;
          tester.view.devicePixelRatio = 3;
          addTearDown(tester.view.reset);
          await tester.pumpWidget(MaterialApp(
            theme: theme == 'light' ? SaarthiTheme.light : SaarthiTheme.dark,
            home: screen.value(lang),
          ));
          for (var i = 0; i < 5; i++) {
            await tester.pump(const Duration(milliseconds: 100));
          }
          await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
          await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
          await expectLater(tester, meetsGuideline(textContrastGuideline));
          handle.dispose();
          await tester.pumpWidget(const SizedBox.shrink());
          await tester.pump(const Duration(seconds: 1));
        });
      }
    }
  }
}
