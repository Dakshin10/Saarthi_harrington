import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';

/// U16c: when Smart sight is on, MainScreen shows it plainly. When off, nothing is shown.
void main() {
  setUp(() {
    appLanguage.value = AppLanguage.en;
    ConversationController.shared.reset();
  });
  tearDown(() => SettingsStore.current.value = const SaarthiSettings());

  testWidgets('no Smart sight chip by default', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(home: MainScreen(accessibilityEnabled: true, familyPolling: false)),
    );
    expect(find.byKey(const Key('home_smart_sight_chip')), findsNothing);
  });

  testWidgets('chip appears as soon as Smart sight is turned on', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(home: MainScreen(accessibilityEnabled: true, familyPolling: false)),
    );
    SettingsStore.current.value = const SaarthiSettings(smartSight: true);
    await tester.pump();
    expect(find.byKey(const Key('home_smart_sight_chip')), findsOneWidget);
    expect(find.text('Smart sight on'), findsOneWidget);
  });
}
