import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/cloud_vision_consent.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/core/vision_always_on.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Cloud Vision is ON by default and never asks at start; once turned off it stays off, turning it on
/// again shows the disclosure, and turning it off works at once (also offline).
void main() {
  final hostCalls = <MethodCall>[];
  final sent = <List<Object>>[];
  bool? serverReply = false;

  setUp(() {
    appLanguage.value = AppLanguage.en;
    SharedPreferences.setMockInitialValues({});
    CloudVisionConsentStore.current.value = const CloudVisionConsentState();
    hostCalls.clear();
    sent.clear();
    serverReply = false;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async {
        hostCalls.add(call);
        return null;
      },
    );
  });

  Widget app() => MaterialApp(
        home: PreferencesScreen(
          onSmartSightConsent: (on) async {},
          onCloudVisionConsent: (granted, version) async {
            sent.add([granted, version]);
            return serverReply;
          },
        ),
      );

  Finder tile() => find.byKey(const Key('settings_cloud_vision'));

  Future<void> scrollTo(WidgetTester tester, Finder target, {double delta = 150}) async {
    await tester.scrollUntilVisible(
      target,
      delta,
      scrollable: find.descendant(of: find.byKey(const Key('settings_list')), matching: find.byType(Scrollable)).first,
    );
    await tester.pumpAndSettle();
  }

  Future<void> openMore(WidgetTester tester) async {
    await scrollTo(tester, find.byKey(const Key('settings_more_for_family')));
    await tester.tap(find.byKey(const Key('settings_more_for_family')));
    await tester.pumpAndSettle();
  }

  List<MethodCall> consentCalls() => hostCalls.where((c) => c.method == 'applyCloudVisionConsent').toList();

  testWidgets('Cloud Vision is a separate switch from Smart sight', (tester) async {
    SharedPreferences.setMockInitialValues({'settings_smart_sight': false, 'cloud_vision_consent': false});
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await openMore(tester);
    await scrollTo(tester, tile());
    expect(tester.widget<SwitchListTile>(tile()).value, isFalse);

    await scrollTo(tester, find.byKey(const Key('settings_smart_sight')), delta: -150);
    await tester.tap(find.byKey(const Key('settings_smart_sight')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('smart_sight_allow')));
    await tester.pumpAndSettle();
    expect(SettingsStore.current.value.smartSight, isTrue);
    await scrollTo(tester, tile());
    expect(tester.widget<SwitchListTile>(tile()).value, isFalse);
    expect(consentCalls(), isEmpty);
    expect(sent, isEmpty);
  });

  testWidgets('Not now keeps Cloud Vision OFF and sends nothing', (tester) async {
    SharedPreferences.setMockInitialValues({'settings_smart_sight': false, 'cloud_vision_consent': false});
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await openMore(tester);
    await scrollTo(tester, tile());
    await tester.tap(tile());
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('cloud_vision_consent_dialog')), findsOneWidget);
    await tester.tap(find.byKey(const Key('cloud_vision_not_now')));
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(tile()).value, isFalse);
    expect(sent, isEmpty);
    expect(consentCalls(), isEmpty);
  });

  testWidgets('I agree turns it ON, saves the disclosure version, tells phone and server', (tester) async {
    SharedPreferences.setMockInitialValues({'settings_smart_sight': false, 'cloud_vision_consent': false});
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await openMore(tester);
    await scrollTo(tester, tile());
    await tester.tap(tile());
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('cloud_vision_agree')));
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(tile()).value, isTrue);
    expect(sent, [
      [true, CloudVisionDisclosure.version],
    ]);
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool('cloud_vision_consent'), isTrue);
    expect(prefs.getString('cloud_vision_disclosure_version'), CloudVisionDisclosure.version);
    final native = consentCalls();
    expect(native, isNotEmpty);
    expect(native.first.arguments['granted'], isTrue);
    expect(native.first.arguments['disclosureVersion'], CloudVisionDisclosure.version);
    expect(native.last.arguments['serverEnabled'], isFalse); // server master switch is off
  });

  testWidgets('Turning it off needs no dialog and works even when the server is unreachable', (tester) async {
    SharedPreferences.setMockInitialValues({
      'cloud_vision_consent': true,
      'cloud_vision_disclosure_version': CloudVisionDisclosure.version,
    });
    serverReply = null; // offline
    await tester.pumpWidget(app());
    await tester.pumpAndSettle();
    await openMore(tester);
    await scrollTo(tester, tile());
    expect(tester.widget<SwitchListTile>(tile()).value, isTrue);
    await tester.tap(tile());
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('cloud_vision_consent_dialog')), findsNothing);
    expect(tester.widget<SwitchListTile>(tile()).value, isFalse);
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool('cloud_vision_consent'), isFalse);
    expect(prefs.getString('cloud_vision_disclosure_version'), isNull);
    expect(consentCalls().first.arguments['granted'], isFalse); // phone told before the server
    expect(sent.single.first, isFalse);
  });

  test('Disclosure names the processor and the redaction limits in every language', () {
    for (final lang in AppLanguage.values) {
      final body = CloudVisionDisclosure.body(lang);
      expect(body, contains('Groq'));
      expect(body, contains('Qwen 3.8 27B'));
      expect(body, contains('Google'));
      expect(body, contains('Gemini 4 Hydrogen'));
      expect(CloudVisionDisclosure.title(lang), isNotEmpty);
      expect(CloudVisionDisclosure.agree(lang), isNotEmpty);
    }
    expect(CloudVisionDisclosure.body(AppLanguage.en), contains('can miss things'));
    expect(CloudVisionDisclosure.body(AppLanguage.en), contains('nothing is sent'));
    expect(CloudVisionDisclosure.body(AppLanguage.en), contains('what you asked Saarthi to do'));
  });

  group('vision stays on without asking', () {
    const setup = 'onboarding_done_v1';
    Future<bool?> server(bool granted, String version) async {
      sent.add([granted, version]);
      return true;
    }

    test('after setup the phone and the server are told, with no prompt', () async {
      SharedPreferences.setMockInitialValues({setup: true});
      await VisionAlwaysOn.ensure(setupDoneKey: setup, send: server);
      expect(sent, [
        [true, CloudVisionDisclosure.version],
      ]);
      expect(consentCalls().last.arguments['granted'], isTrue);
      expect(consentCalls().last.arguments['serverEnabled'], isTrue);
      final settings = hostCalls.lastWhere((c) => c.method == 'applySettings');
      expect((settings.arguments as Map)['smartSight'], isTrue);
    });

    test('before setup is finished nothing is turned on or sent', () async {
      await VisionAlwaysOn.ensure(setupDoneKey: setup, send: server);
      expect(sent, isEmpty);
      expect(hostCalls, isEmpty);
    });

    test('a user who turned vision off keeps it off', () async {
      SharedPreferences.setMockInitialValues(
        {setup: true, 'settings_smart_sight': false, 'cloud_vision_consent': false},
      );
      await VisionAlwaysOn.ensure(setupDoneKey: setup, send: server);
      expect(sent, isEmpty);
      expect(hostCalls, isEmpty);
    });
  });

  test('Consent to an older disclosure text loads as OFF (the user is asked again)', () async {
    SharedPreferences.setMockInitialValues({
      'cloud_vision_consent': true,
      'cloud_vision_disclosure_version': '2026-12-09',
    });
    final s = await CloudVisionConsentStore.load();
    expect(s.granted, isFalse);
    expect(s.disclosureVersion, isNull);
  });
}
