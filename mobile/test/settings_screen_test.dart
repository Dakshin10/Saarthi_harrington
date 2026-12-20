import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// U16b: Settings screen — Simple section at top, More settings (for family) expandable,
/// separate Smart sight consent, developer tools under Advanced, no Medicines/Family duplicates.
void main() {
  final hostCalls = <MethodCall>[];
  final consentCalls = <bool>[];

  setUp(() {
    appLanguage.value = AppLanguage.en;
    SharedPreferences.setMockInitialValues({});
    SettingsStore.current.value = const SaarthiSettings();
    hostCalls.clear();
    consentCalls.clear();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async {
        hostCalls.add(call);
        return null;
      },
    );
  });

  Widget app() => MaterialApp(
        home: PreferencesScreen(onSmartSightConsent: (on) async => consentCalls.add(on)),
      );

  Finder list() => find.byKey(const Key('settings_list'));

  Future<void> scrollTo(WidgetTester tester, Finder target) async {
    await tester.scrollUntilVisible(
      target,
      150,
      scrollable: find.descendant(of: list(), matching: find.byType(Scrollable)).first,
    );
    await tester.pumpAndSettle();
  }

  Future<void> expandMore(WidgetTester tester) async {
    await scrollTo(tester, find.byKey(const Key('settings_more_for_family')));
    await tester.tap(find.byKey(const Key('settings_more_for_family')));
    await tester.pumpAndSettle();
  }

  testWidgets('Top Simple section shows language & voice only; no Medicines or Family sections',
      (tester) async {
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('settings_app_language')), findsOneWidget);
    await scrollTo(tester, find.byKey(const Key('settings_speaking_language')));
    expect(find.byKey(const Key('settings_speaking_language')), findsOneWidget);
    await scrollTo(tester, find.byKey(const Key('settings_speech_rate')));
    expect(find.byKey(const Key('settings_speech_rate')), findsOneWidget);
    await scrollTo(tester, find.byKey(const Key('settings_natural_voice')));
    expect(find.byKey(const Key('settings_natural_voice')), findsOneWidget);
    await scrollTo(tester, find.byKey(const Key('settings_voice')));
    expect(find.byKey(const Key('settings_voice')), findsOneWidget);

    expect(find.byKey(const Key('family_connect_tile')), findsNothing);
    expect(find.byKey(const Key('med_section')), findsNothing);
    expect(find.byKey(const Key('add_local_med_btn')), findsNothing);
  });

  testWidgets('Always confirm defaults OFF and Smart sight ON inside More settings', (tester) async {
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await expandMore(tester);
    await scrollTo(tester, find.byKey(const Key('settings_always_confirm')));
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('settings_always_confirm'))).value, isFalse);
    await scrollTo(tester, find.byKey(const Key('settings_smart_sight')));
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('settings_smart_sight'))).value, isTrue);
    expect(find.text('Visual fallback (opt-in)'), findsNothing);
  });

  testWidgets('Turning Smart sight on again explains it; Not now keeps it OFF', (tester) async {
    SharedPreferences.setMockInitialValues({'settings_smart_sight': false});
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await expandMore(tester);
    await scrollTo(tester, find.byKey(const Key('settings_smart_sight')));
    await tester.tap(find.byKey(const Key('settings_smart_sight')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('smart_sight_consent_dialog')), findsOneWidget);
    await tester.tap(find.byKey(const Key('smart_sight_not_now')));
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('settings_smart_sight'))).value, isFalse);
    expect(consentCalls, isEmpty);
    expect(SettingsStore.current.value.smartSight, isFalse);
  });

  testWidgets('Smart sight Allow turns it ON, saves it and tells the phone', (tester) async {
    SharedPreferences.setMockInitialValues({'settings_smart_sight': false});
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await expandMore(tester);
    await scrollTo(tester, find.byKey(const Key('settings_smart_sight')));
    await tester.tap(find.byKey(const Key('settings_smart_sight')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('smart_sight_allow')));
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('settings_smart_sight'))).value, isTrue);
    expect(consentCalls, [true]);
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool('settings_smart_sight'), isTrue);
    expect(hostCalls.where((c) => c.method == 'applySettings'), isNotEmpty);

    await tester.tap(find.byKey(const Key('settings_smart_sight')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('smart_sight_consent_dialog')), findsNothing);
    expect(consentCalls, [true, false]);
  });

  testWidgets('Saarthi bubble in other apps is OFF by default and saves when turned on (U17c)', (tester) async {
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await expandMore(tester);
    await scrollTo(tester, find.byKey(const Key('settings_orb_always')));
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('settings_orb_always'))).value, isFalse);
    await tester.tap(find.byKey(const Key('settings_orb_always')));
    await tester.pumpAndSettle();
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool('settings_orb_always_available'), isTrue);
  });

  testWidgets('Saved settings are shown when the screen opens', (tester) async {
    SharedPreferences.setMockInitialValues({'settings_always_confirm': true});
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await expandMore(tester);
    await scrollTo(tester, find.byKey(const Key('settings_always_confirm')));
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('settings_always_confirm'))).value, isTrue);
  });

  testWidgets('Server tools are hidden under Advanced inside More settings (B-20)', (tester) async {
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('server_url_field')), findsNothing);
    await expandMore(tester);
    await scrollTo(tester, find.byKey(const Key('settings_advanced')));
    await tester.tap(find.byKey(const Key('settings_advanced')));
    await tester.pumpAndSettle();
    await scrollTo(tester, find.byKey(const Key('server_url_field')));
    expect(find.byKey(const Key('server_url_field')), findsOneWidget);
  });
}
