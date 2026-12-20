import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/app_theme.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/features/main/main_screen.dart';

import 'support/type_box.dart';

GuidancePlan plan({
  String? app = 'com.whatsapp',
  bool grounded = true,
  bool live = false,
  bool serverConfirm = false,
  double? confidence,
  String? goal = 'Send a WhatsApp message',
  int steps = 3,
  bool launch = true,
}) =>
    GuidancePlan(
      replyText: 'ok',
      appPackage: app,
      steps: List.generate(steps, (i) => GuidanceStepItem(caption: 'Tap $i', speechText: 'Tap $i', labels: ['T$i'])),
      isGroundedPlan: grounded,
      isLiveAgent: live,
      serverConfirmRequested: serverConfirm,
      confidence: confidence,
      goal: goal,
      launchTargetOnStart: launch,
    );

class _FakeApi extends SaarthiBackendApi {
  _FakeApi(this.next);
  final GuidancePlan next;
  @override
  Future<GuidancePlan> sendUtterance(String message, AppLanguage lang) async => next;
  @override
  Future<void> prewarmSession(AppLanguage lang) async {}
}

void main() {
  group('Confirm gate on the voice screen', () {
    const host = MethodChannel('ai.saarthi/host');
    final calls = <String>[];
    setUp(() {
      calls.clear();
      appLanguage.value = AppLanguage.en;
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(host, (c) async {
        calls.add(c.method);
        if (c.method == 'handleVoiceCommand') return false;
        if (c.method == 'getTaskOutcomes') return <dynamic>[];
        return true;
      });
    });

    testWidgets('ambiguous plan asks Yes / No; Yes starts guidance', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan(app: null, goal: 'Open the app')),
        ),
      ));
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'open it');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('voice_session_choice_1')), findsOneWidget);
      expect(calls, isNot(contains('startGuidance')));

      await tester.ensureVisible(find.byKey(const Key('voice_session_choice_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('voice_session_choice_0')));
      await tester.pumpAndSettle();
      expect(calls, contains('startGuidance'));
      expect(find.byKey(const Key('voice_session_choice_1')), findsNothing);
    });

    testWidgets('No asks what else, without starting guidance', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan(app: null, goal: 'Open the app')),
        ),
      ));
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'open it');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('voice_session_choice_1')), findsOneWidget);
      await tester.ensureVisible(find.byKey(const Key('voice_session_choice_1')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('voice_session_choice_1')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('voice_session_choice_1')), findsNothing);
      expect(calls, isNot(contains('startGuidance')));
    });

    testWidgets('grounded low-risk plan starts without asking', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan()),
        ),
      ));
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'send a whatsapp message');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('voice_session_choice_1')), findsNothing);
      expect(calls, contains('startGuidance'));
    });

    testWidgets('saved "Always check with me" setting asks inline even for a clear plan (U16c)', (tester) async {
      SettingsStore.current.value = const SaarthiSettings(alwaysConfirm: true);
      addTearDown(() => SettingsStore.current.value = const SaarthiSettings());
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan()),
        ),
      ));
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'send a whatsapp message');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('voice_session_choice_1')), findsOneWidget);
      expect(calls, isNot(contains('startGuidance')));
    });
  });
}
