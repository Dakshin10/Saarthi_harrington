import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    ConversationController.shared.reset();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async => call.method == 'getTaskOutcomes' ? <dynamic>[] : null,
    );
  });

  testWidgets('PreferencesScreen renders Simple section and expands More settings', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: PreferencesScreen()));
    expect(find.text('App language'), findsOneWidget);
    expect(find.text('English'), findsAtLeastNWidgets(1));
    expect(find.text('தமிழ்'), findsAtLeastNWidgets(1));
    expect(find.text('हिन्दी'), findsAtLeastNWidgets(1));

    final list = find.descendant(of: find.byKey(const Key('settings_list')), matching: find.byType(Scrollable)).first;
    await tester.scrollUntilVisible(find.byKey(const Key('settings_speaking_language')), 150, scrollable: list);
    expect(find.text('Speaking language'), findsOneWidget);

    await tester.scrollUntilVisible(find.byKey(const Key('settings_more_for_family')), 150, scrollable: list);
    await tester.ensureVisible(find.byKey(const Key('settings_more_for_family')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('settings_more_for_family')));
    await tester.pumpAndSettle();

    await tester.scrollUntilVisible(find.text('Share contact names'), 150, scrollable: list);
    expect(find.text('Smart sight'), findsOneWidget);
    expect(find.text('Share contact names'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Simple Home Screen'), 150, scrollable: list);
    expect(find.text('Simple Home Screen'), findsOneWidget);

    await tester.scrollUntilVisible(find.byKey(const Key('settings_advanced')), 150, scrollable: list);
    await tester.ensureVisible(find.byKey(const Key('settings_advanced')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('settings_advanced')));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Live AI Server URL'), 150, scrollable: list);
    expect(find.text('Live AI Server URL'), findsOneWidget);
    expect(find.byKey(const Key('server_url_field')), findsOneWidget);
  });

  testWidgets('MainScreen shows Talk to Saarthi, type field, and language selector',
      (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: MainScreen(
          accessibilityEnabled: false,
          familyPolling: false,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Accessibility is turned off'), findsOneWidget);
    final list = find.byType(Scrollable).first;
    await tester.scrollUntilVisible(find.byKey(const Key('main_type_field')), 150, scrollable: list);
    expect(find.text('Talk to Saarthi'), findsOneWidget);
    expect(find.byKey(const Key('main_type_field')), findsOneWidget);

    await tester.scrollUntilVisible(find.byKey(const Key('home_language_chip')), -150, scrollable: list);
    await tester.tap(find.byKey(const Key('home_language_chip')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(find.text('सारथी से बात करें'), findsOneWidget);
    expect(find.text('Talk to Saarthi'), findsNothing);
  });
}
