import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/companion/companion_bridge.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/onboarding/onboarding_screen.dart';
import 'package:saarthi/features/onboarding/welcome/welcome_flow.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:saarthi/main.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// U20a: app-level journeys through the real SaarthiApp (routes, main screen, settings, orb contract),
/// with only the phone channel mocked. Device-only behaviour is listed in docs/DEVICE_CHECKS.md.
void main() {
  final calls = <MethodCall>[];
  var a11yOn = true;

  setUp(() {
    calls.clear();
    a11yOn = true;
    appLanguage.value = AppLanguage.en;
    SettingsStore.current.value = const SaarthiSettings();
    ConversationController.shared.reset();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async {
        calls.add(call);
        return switch (call.method) {
          'getTaskOutcomes' => <dynamic>[],
          'getPermissionsStatus' => <String, dynamic>{'accessibility': a11yOn, 'overlay': true},
          _ => null,
        };
      },
    );
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('flutter.baseflow.com/permissions/methods'),
      (call) async => call.method == 'checkPermissionStatus' ? 1 : null,
    );
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      CompanionBridge.channel,
      (_) async => null,
    );
  });

  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(CompanionBridge.channel, null);
  });

  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 10; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
  }

  testWidgets('first run (accessibility not yet on) opens onboarding', (tester) async {
    SharedPreferences.setMockInitialValues({});
    a11yOn = false;
    await tester.pumpWidget(const SaarthiApp());
    await settle(tester);
    expect(find.byType(WelcomeFlow), findsOneWidget);
    expect(find.byType(MainScreen), findsNothing);
  });

  testWidgets('returning user lands on MainScreen with no bottom navigation bar', (tester) async {
    SharedPreferences.setMockInitialValues({kOnboardingDoneKey: true});
    await tester.pumpWidget(const SaarthiApp());
    await settle(tester);
    expect(find.byType(MainScreen), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
  });

  testWidgets('leaving Saarthi asks the phone about the orb; coming back hides it (U17)', (tester) async {
    SharedPreferences.setMockInitialValues({kOnboardingDoneKey: true});
    await tester.pumpWidget(const SaarthiApp());
    await settle(tester);
    calls.clear();
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    await tester.pump();
    expect(calls.where((c) => c.method == 'showFloatingBubble').length, 1);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pump();
    expect(calls.where((c) => c.method == 'hideFloatingBubble').length, 1);
  });

  testWidgets('a setting changed in Settings survives an app restart', (tester) async {
    SharedPreferences.setMockInitialValues({kOnboardingDoneKey: true});
    await tester.pumpWidget(const SaarthiApp());
    await settle(tester);
    await tester.tap(find.byKey(const Key('main_settings_btn')));
    await settle(tester);
    expect(find.byType(PreferencesScreen), findsOneWidget);

    final list = find.descendant(of: find.byKey(const Key('settings_list')), matching: find.byType(Scrollable)).first;
    await tester.scrollUntilVisible(find.byKey(const Key('settings_more_for_family')), 150, scrollable: list);
    await tester.tap(find.byKey(const Key('settings_more_for_family')));
    await settle(tester);
    await tester.scrollUntilVisible(find.byKey(const Key('settings_always_confirm')), 150, scrollable: list);
    await tester.ensureVisible(find.byKey(const Key('settings_always_confirm')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('settings_always_confirm')));
    await settle(tester);

    SettingsStore.current.value = const SaarthiSettings();
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pumpWidget(const SaarthiApp());
    await settle(tester);
    expect((await SettingsStore.load()).alwaysConfirm, isTrue);
    expect(calls.where((c) => c.method == 'applySettings'), isNotEmpty);
  });

  testWidgets('language picked on MainScreen carries to Settings', (tester) async {
    SharedPreferences.setMockInitialValues({kOnboardingDoneKey: true});
    await tester.pumpWidget(const SaarthiApp());
    await settle(tester);
    await tester.tap(find.byKey(const Key('home_language_chip')));
    await settle(tester);
    await tester.tap(find.text('தமிழ்').last);
    await settle(tester);
    await tester.tap(find.byKey(const Key('main_settings_btn')));
    await settle(tester);
    expect(find.text('அமைப்புகள்'), findsWidgets);
  });
}
