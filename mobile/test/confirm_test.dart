import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/app_theme.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/features/confirm/confirm_card.dart';
import 'package:saarthi/features/main/main_screen.dart';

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
  group('ConfirmCard', () {
    Widget app(Widget child) => MaterialApp(
          theme: SaarthiTheme.light,
          home: Scaffold(body: SingleChildScrollView(child: child)),
        );

    testWidgets('shows the understood task inline with Yes and No', (tester) async {
      var yesCount = 0;
      var noCount = 0;
      await tester.pumpWidget(
        app(
          ConfirmCard(
            lang: AppLanguage.en,
            taskText: 'Send a WhatsApp message',
            onYes: () => yesCount++,
            onNo: () => noCount++,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('I understood this:'), findsOneWidget);
      expect(find.text('Send a WhatsApp message'), findsOneWidget);
      expect(find.text('Shall I guide you?'), findsOneWidget);
      expect(find.byKey(const Key('confirm_yes')), findsOneWidget);
      expect(find.byKey(const Key('confirm_no')), findsOneWidget);
      expect(tester.getSize(find.byKey(const Key('confirm_yes'))).height, greaterThanOrEqualTo(56));
      expect(tester.getSize(find.byKey(const Key('confirm_no'))).height, greaterThanOrEqualTo(48));

      await tester.tap(find.byKey(const Key('confirm_yes')));
      await tester.pumpAndSettle();
      expect(yesCount, 1);
      expect(noCount, 0);
    });

    testWidgets('voice "no" (Tamil) triggers onNo', (tester) async {
      var yesCount = 0;
      var noCount = 0;
      await tester.pumpWidget(
        app(
          ConfirmCard(
            lang: AppLanguage.ta,
            taskText: 'WhatsApp செய்தி அனுப்பு',
            onYes: () => yesCount++,
            onNo: () => noCount++,
            listenForAnswer: () async => 'இல்லை',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(yesCount, 0);
      expect(noCount, 1);
    });

    testWidgets('voice "yes" triggers onYes', (tester) async {
      var yesCount = 0;
      var noCount = 0;
      await tester.pumpWidget(
        app(
          ConfirmCard(
            lang: AppLanguage.en,
            taskText: 'Send a WhatsApp message',
            onYes: () => yesCount++,
            onNo: () => noCount++,
            listenForAnswer: () async => 'yes',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(yesCount, 1);
      expect(noCount, 0);
    });
  });

  group('Inline confirm gate on MainScreen', () {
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

    testWidgets('ambiguous plan shows inline ConfirmCard; Yes starts guidance', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan(app: null, goal: 'Open the app')),
        ),
      ));
      await tester.enterText(find.byKey(const Key('main_type_field')), 'open it');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('inline_confirm_card')), findsOneWidget);
      expect(calls, isNot(contains('startGuidance')));

      await tester.ensureVisible(find.byKey(const Key('confirm_yes')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('confirm_yes')));
      await tester.pumpAndSettle();
      expect(calls, contains('startGuidance'));
      expect(find.byKey(const Key('inline_confirm_card')), findsNothing);
    });

    testWidgets('No dismisses inline ConfirmCard without starting guidance', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan(app: null, goal: 'Open the app')),
        ),
      ));
      await tester.enterText(find.byKey(const Key('main_type_field')), 'open it');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('inline_confirm_card')), findsOneWidget);
      await tester.ensureVisible(find.byKey(const Key('confirm_no')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('confirm_no')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('inline_confirm_card')), findsNothing);
      expect(calls, isNot(contains('startGuidance')));
    });

    testWidgets('Confirm removes the "Preparing" banner so Yes / No are not covered (device J1)', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan(app: null, goal: 'Open the app')),
        ),
      ));
      await tester.enterText(find.byKey(const Key('main_type_field')), 'open it');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('inline_confirm_card')), findsOneWidget);
      expect(calls, contains('hidePreparingGuide'));
    });

    testWidgets('grounded low-risk plan skips inline ConfirmCard', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan()),
        ),
      ));
      await tester.enterText(find.byKey(const Key('main_type_field')), 'send a whatsapp message');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('inline_confirm_card')), findsNothing);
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
      await tester.enterText(find.byKey(const Key('main_type_field')), 'send a whatsapp message');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('inline_confirm_card')), findsOneWidget);
      expect(calls, isNot(contains('startGuidance')));
    });

    testWidgets('voice answer on inline ConfirmCard starts guidance when yes is spoken', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: _FakeApi(plan(app: null, goal: 'Open the app')),
          listenForConfirmOverride: () async => 'yes',
        ),
      ));
      await tester.enterText(find.byKey(const Key('main_type_field')), 'open it');
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();

      expect(calls, contains('startGuidance'));
    });
  });
}
