import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/companion/companion_bridge.dart';
import 'package:saarthi/companion/med/medicines_screen.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/app_theme.dart';
import 'package:saarthi/core/saarthi_fonts.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/onboarding/onboarding_screen.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'support/voice_screens.dart';

/// U18: multilingual visual regression matrix. Every consolidated screen is laid out with the
/// bundled Noto fonts in all 6 languages, at text scale 1.0 / 1.3 / 2.0, in light and dark,
/// on a small phone (360×640 dp). Any overflow or layout error fails the test.
Future<void> _loadFonts() async {
  for (final entry in SaarthiFonts.assets.entries) {
    final loader = FontLoader(entry.key);
    for (final path in entry.value) {
      loader.addFont(rootBundle.load(path));
    }
    await loader.load();
  }
}

const _smallPhone = Size(360, 640);
const _scales = [1.0, 1.3, 2.0];

final _screens = <String, Widget Function(AppLanguage lang)>{
  'main_ready': (_) => const MainScreen(accessibilityEnabled: true, familyPolling: false),
  'main_setup_needed': (_) => const MainScreen(accessibilityEnabled: false, familyPolling: false),
  'medicines': (_) => MedicinesScreen(load: () async => const []),
  'settings': (_) => PreferencesScreen(onSmartSightConsent: (_) async {}),
  'voice_listening': voiceListening,
  'voice_confirming': voiceConfirming,
  'voice_action': voiceStartingAction,
  'voice_offline': voiceOfflineScreen,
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
    ActionMode.reset();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async => switch (call.method) {
        'getTaskOutcomes' => <dynamic>[],
        'getPermissionsStatus' => <String, dynamic>{},
        _ => null,
      },
    );
  });

  for (final screen in _screens.entries) {
    for (final lang in AppLanguage.values) {
      for (final theme in const ['light', 'dark']) {
        for (final scale in _scales) {
          testWidgets('${screen.key} · ${lang.name} · $theme · ${scale}x fits a small phone', (tester) async {
            appLanguage.value = lang;
            tester.view.physicalSize = _smallPhone * 3;
            tester.view.devicePixelRatio = 3;
            addTearDown(tester.view.reset);
            await tester.pumpWidget(MaterialApp(
              theme: theme == 'light' ? SaarthiTheme.light : SaarthiTheme.dark,
              home: MediaQuery(
                data: MediaQueryData(size: _smallPhone, textScaler: TextScaler.linear(scale)),
                child: screen.value(lang),
              ),
            ));
            for (var i = 0; i < 5; i++) {
              await tester.pump(const Duration(milliseconds: 100));
            }
            final error = tester.takeException();
            expect(
              error,
              isNull,
              reason: '${screen.key} ${lang.name} $theme ${scale}x\n'
                  '${error is FlutterError ? error.toStringDeep() : error}',
            );
            await tester.pumpWidget(const SizedBox.shrink());
            await tester.pump(const Duration(seconds: 1));
          });
        }
      }
    }
  }
}
