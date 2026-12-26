import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/conversation_language.dart';
import 'package:saarthi/core/widget_tap.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/onboarding/onboarding_screen.dart' show kOnboardingDoneKey;
import 'package:saarthi/features/preferences/preferences_screen.dart';
import 'package:saarthi/features/voice_session/voice_session_types.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// A tap on a home screen widget: what the app does with it.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('ai.saarthi/host');
  late ConversationController controller;
  late List<String> calls;
  Map<String, String?>? waitingTap;

  setUp(() {
    SharedPreferences.setMockInitialValues({kOnboardingDoneKey: true});
    appLanguage.value = AppLanguage.en;
    conversationLanguage.value = AppLanguage.en;
    ActionMode.reset();
    ConversationController.shared.reset();
    calls = [];
    waitingTap = null;
    // The online check never answers, so the conversation stays in "Listening".
    controller = ConversationController(connectivityChecker: () => Completer<bool>().future);
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel, (call) async {
      calls.add(call.method);
      if (call.method == 'takeWidgetTap') {
        final tap = waitingTap;
        waitingTap = null;
        return tap;
      }
      if (call.method == 'takePendingRequest') return null;
      if (call.method == 'actionModeStatus') return null;
      return call.method == 'getTaskOutcomes' ? <dynamic>[] : true;
    });
  });

  tearDown(() {
    ActionMode.reset();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel, null);
  });

  Future<void> openMain(WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(home: MainScreen(accessibilityEnabled: true, familyPolling: false, controller: controller)),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
  }

  Future<void> comeBack(WidgetTester tester) async {
    for (final s in [
      AppLifecycleState.inactive,
      AppLifecycleState.hidden,
      AppLifecycleState.paused,
      AppLifecycleState.hidden,
      AppLifecycleState.inactive,
      AppLifecycleState.resumed,
    ]) {
      tester.binding.handleAppLifecycleStateChanged(s);
    }
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
  }

  test('only the listed names are taps', () {
    expect(WidgetTap.from({'action': 'talk'})!.action, WidgetAction.talk);
    expect(WidgetTap.from({'action': 'open_app'})!.action, WidgetAction.openApp);
    expect(WidgetTap.from({'mode': 'action'})!.mode, AssistMode.action);
    expect(WidgetTap.from({'action': 'call 1930'}), isNull);
    expect(WidgetTap.from({'action': 'talk', 'mode': 'admin'}), isNull);
    expect(WidgetTap.from({}), isNull);
    expect(WidgetTap.from(null), isNull);
  });

  test('a new app language redraws the widgets', () async {
    await appLanguage.setLanguage(AppLanguage.ta);
    expect(calls, contains('actionRedrawWidgets'));
  });

  testWidgets('a tap that starts the app listens at once', (tester) async {
    waitingTap = {'action': 'talk'};
    await openMain(tester);
    expect(controller.voice.isOpen, isTrue);
    expect(controller.voice.state.stage, VoiceSessionStage.listening);
  });

  testWidgets('a shortcut asks its question before it listens', (tester) async {
    waitingTap = {'action': 'open_app'};
    await openMain(tester);
    expect(controller.voice.state.promptText, 'Which app should I open?');
    expect(calls, contains('speakAndWait'));
    expect(controller.voice.state.stage, VoiceSessionStage.listening);
  });

  testWidgets('no tap: the microphone stays closed, also on coming back later', (tester) async {
    await openMain(tester);
    expect(controller.voice.isOpen, isFalse);
    waitingTap = {'action': 'talk'};
    await comeBack(tester);
    expect(controller.voice.isOpen, isTrue);
    await comeBack(tester);
    expect(controller.voice.isOpen, isFalse, reason: 'one tap opens the microphone once');
  });

  testWidgets('a tap goes back to the main page from Settings', (tester) async {
    await openMain(tester);
    unawaited(tester
        .state<NavigatorState>(find.byType(Navigator))
        .push(MaterialPageRoute<void>(builder: (_) => const PreferencesScreen())));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    waitingTap = {'action': 'talk'};
    await comeBack(tester);
    expect(find.byType(PreferencesScreen), findsNothing);
    expect(controller.voice.state.stage, VoiceSessionStage.listening);
  });

  testWidgets('an open conversation is ended before a new one starts', (tester) async {
    await openMain(tester);
    controller.voice.open(listen: true);
    final oldTurn = controller.voice.state.turnId;
    calls.clear();
    waitingTap = {'action': 'talk'};
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(calls, contains('stopVoiceInput'));
    expect(controller.voice.state.turnId, greaterThan(oldTurn));
    expect(controller.voice.state.stage, VoiceSessionStage.listening);
    await tester.pump(const Duration(seconds: 3)); // the first recording's wait for the microphone
  });

  testWidgets('with the setup unfinished a tap shows the setup and does not listen', (tester) async {
    SharedPreferences.setMockInitialValues({});
    waitingTap = {'action': 'talk'};
    await tester.pumpWidget(MaterialApp(
      initialRoute: '/home',
      onGenerateInitialRoutes: (_) => [
        MaterialPageRoute<void>(
          builder: (_) => MainScreen(accessibilityEnabled: true, familyPolling: false, controller: controller),
        ),
      ],
      routes: {'/': (_) => const Text('setup')},
    ));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text('setup'), findsOneWidget);
    expect(controller.voice.isOpen, isFalse);
  });

  testWidgets('the tap waits until the mode has been read', (tester) async {
    final status = Completer<Map<String, dynamic>?>();
    ActionMode.readStatus = () => status.future;
    waitingTap = {'action': 'talk', 'mode': 'action'};
    await openMain(tester);
    expect(controller.voice.isOpen, isFalse);
    status.complete({'available': true, 'consent': true});
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(ActionMode.mode.value, AssistMode.action);
    expect(controller.voice.state.stage, VoiceSessionStage.listening);
  });

  group('one mode for the app and the widget', () {
    late Map<String, dynamic> status;
    late List<AssistMode> saved;

    setUp(() {
      status = {'available': true, 'consent': true, 'mode': 'action'};
      saved = [];
      ActionMode.readStatus = () async => status;
      ActionMode.writeMode = (m) async => saved.add(m);
      ActionMode.writeConsent = (_) async => true;
    });

    test('the mode chosen on the widget is read at the start', () async {
      await ActionMode.refresh();
      expect(ActionMode.mode.value, AssistMode.action);
      status = {'available': true, 'consent': true, 'mode': 'guide'};
      await ActionMode.refresh();
      expect(ActionMode.mode.value, AssistMode.guide);
      expect(saved, isEmpty, reason: 'reading is not a new choice');
    });

    test('without consent the mode is Guide, whatever was saved', () async {
      status = {'available': true, 'consent': false, 'mode': 'action'};
      await ActionMode.refresh();
      expect(ActionMode.mode.value, AssistMode.guide);
    });

    test('a choice in the app is saved for the widget', () async {
      await ActionMode.refresh();
      ActionMode.select(AssistMode.guide);
      expect(saved, [AssistMode.guide]);
      await ActionMode.setConsent(true);
      expect(saved, [AssistMode.guide, AssistMode.action]);
    });

    testWidgets('a mode changed on the home screen shows when the user comes back', (tester) async {
      status = {'available': true, 'consent': true, 'mode': 'guide'};
      await openMain(tester);
      expect(ActionMode.mode.value, AssistMode.guide);
      status = {'available': true, 'consent': true, 'mode': 'action'};
      await comeBack(tester);
      expect(ActionMode.mode.value, AssistMode.action);
    });
  });

  testWidgets('without consent a tap on Action shows the consent page and does not listen', (tester) async {
    ActionMode.readStatus = () async => {'available': true, 'consent': false};
    waitingTap = {'mode': 'action'};
    await openMain(tester);
    expect(find.byKey(const Key('action_consent_dialog')), findsOneWidget);
    expect(ActionMode.mode.value, AssistMode.guide);
    expect(controller.voice.isOpen, isFalse);
  });
}
