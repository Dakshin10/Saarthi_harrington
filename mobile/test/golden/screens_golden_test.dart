import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/companion/companion_bridge.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/app_theme.dart';
import 'package:saarthi/core/saarthi_flower.dart';
import 'package:saarthi/core/saarthi_fonts.dart';
import 'package:saarthi/core/saarthi_glass.dart';
import 'package:saarthi/core/user_profile.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/voice_screens.dart';

/// U18b: reference images of the key screens, every AppLanguage (EN / TA / HI / KN / TE / ML),
/// light and dark, with the bundled fonts.
/// Regenerate after an intended visual change:  flutter test test/golden --update-goldens
Future<void> _loadFonts() async {
  for (final entry in SaarthiFonts.assets.entries) {
    final loader = FontLoader(entry.key);
    for (final path in entry.value) {
      loader.addFont(rootBundle.load(path));
    }
    await loader.load();
  }
  // The serif comes from the phone; a bundled font stands in for it here.
  final serif = FontLoader(SaarthiFonts.serif)..addFont(rootBundle.load('assets/fonts/NotoSans-Bold.ttf'));
  await serif.load();
  final icons = FontLoader('MaterialIcons')..addFont(rootBundle.load('fonts/MaterialIcons-Regular.otf'));
  await icons.load();
}

final _screens = <String, Widget Function(AppLanguage lang)>{
  'main': (_) => MainScreen(
        accessibilityEnabled: true,
        familyPolling: false,
        now: () => DateTime(2026, 1, 1, 9),
      ),
  'settings': (_) => PreferencesScreen(onSmartSightConsent: (_) async {}),
  'voice_listening': voiceListening,
  'voice_confirming': voiceConfirming,
  'voice_action': voiceStartingAction,
};

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(_loadFonts);

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    UserProfileStore.current.value = const UserProfile();
    ConversationController.shared.reset();
    CompanionBridge.familyConnected.value = false;
    ActionMode.reset();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async => call.method == 'getTaskOutcomes' ? <dynamic>[] : null,
    );
  });

  for (final screen in _screens.entries) {
    for (final lang in AppLanguage.values) {
      for (final theme in const ['light', 'dark']) {
        testWidgets('${screen.key} ${lang.name} $theme', (tester) async {
          // Soft shadows are part of the look. The test framework wants the default back at the end.
          debugDisableShadows = false;
          appLanguage.value = lang;
          tester.view.physicalSize = const Size(390, 844) * 2;
          tester.view.devicePixelRatio = 2;
          addTearDown(tester.view.reset);
          await tester.pumpWidget(MaterialApp(
            debugShowCheckedModeBanner: false,
            theme: theme == 'light' ? SaarthiTheme.light : SaarthiTheme.dark,
            home: screen.value(lang),
          ));
          for (var i = 0; i < 5; i++) {
            await tester.pump(const Duration(milliseconds: 100));
          }
          await expectLater(
            find.byType(MaterialApp),
            matchesGoldenFile('goldens/${screen.key}_${lang.name}_$theme.png'),
          );
          debugDisableShadows = true;
          await tester.pumpWidget(const SizedBox.shrink());
          await tester.pump(const Duration(seconds: 1));
        });
      }
    }
  }

  testWidgets('flower states', (tester) async {
    tester.view.physicalSize = const Size(1700, 460);
    tester.view.devicePixelRatio = 2;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(MaterialApp(
      debugShowCheckedModeBanner: false,
      theme: SaarthiTheme.light,
      home: SaarthiScaffold(
        body: Center(
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: [
              for (final mood in BloomMood.values)
                if (mood != BloomMood.speaking) SaarthiBloom(size: 76, mood: mood, assemble: false),
            ],
          ),
        ),
      ),
    ));
    await tester.pump(const Duration(milliseconds: 500));
    await expectLater(find.byType(MaterialApp), matchesGoldenFile('goldens/flower_states.png'));
    await tester.pumpWidget(const SizedBox.shrink());
  });
}
