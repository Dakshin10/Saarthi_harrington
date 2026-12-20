import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/voice_session/voice_session_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The voice screen's life on top of another screen: closing, the background, and cards above it.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('ai.saarthi/host');
  late ConversationController controller;
  late List<String> calls;
  String? pendingRequest;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    ConversationController.shared.reset();
    calls = [];
    pendingRequest = null;
    // The online check never answers, so the screen stays in "Listening".
    controller = ConversationController(connectivityChecker: () => Completer<bool>().future);
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel, (call) async {
      calls.add(call.method);
      if (call.method == 'takePendingRequest') {
        final request = pendingRequest;
        pendingRequest = null;
        return request;
      }
      if (call.method == 'handleVoiceCommand') return false;
      return call.method == 'getTaskOutcomes' ? <dynamic>[] : true;
    });
  });

  tearDown(() =>
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel, null));

  void lifecycle(WidgetTester tester, List<AppLifecycleState> states) =>
      states.forEach(tester.binding.handleAppLifecycleStateChanged);

  Future<NavigatorState> openScreen(WidgetTester tester) async {
    await tester.pumpWidget(const MaterialApp(home: Text('home')));
    final navigator = tester.state<NavigatorState>(find.byType(Navigator));
    controller.voice.open(listen: true);
    unawaited(navigator.push(voiceSessionRoute(controller)));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byType(VoiceSessionScreen), findsOneWidget);
    return navigator;
  }

  testWidgets('the close button stops the mic and the voice', (tester) async {
    await openScreen(tester);
    await tester.tap(find.byKey(const Key('voice_session_close')));
    await tester.pumpAndSettle();
    expect(find.text('home'), findsOneWidget);
    expect(calls, containsAll(['stopVoiceInput', 'stopSpeaking']));
    expect(controller.voice.isOpen, isFalse);
  });

  testWidgets('the back gesture ends the conversation too', (tester) async {
    await openScreen(tester);
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(controller.voice.isOpen, isFalse);
    expect(calls, contains('stopVoiceInput'));
  });

  testWidgets('a permission dialog (inactive) does not close it, the background does', (tester) async {
    await openScreen(tester);
    lifecycle(tester, [AppLifecycleState.inactive]);
    await tester.pump();
    expect(controller.voice.isOpen, isTrue);
    lifecycle(tester, [AppLifecycleState.hidden]);
    await tester.pump();
    expect(controller.voice.isOpen, isFalse);
    lifecycle(tester, [AppLifecycleState.inactive, AppLifecycleState.resumed]);
    await tester.pumpAndSettle();
    expect(find.text('home'), findsOneWidget);
  });

  testWidgets('going to the background never removes a card shown on top', (tester) async {
    final navigator = await openScreen(tester);
    unawaited(navigator.push(MaterialPageRoute<void>(builder: (_) => const Text('emergency card'))));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    lifecycle(tester, [
      AppLifecycleState.inactive,
      AppLifecycleState.hidden,
      AppLifecycleState.inactive,
      AppLifecycleState.resumed,
    ]);
    await tester.pumpAndSettle();
    expect(find.text('emergency card'), findsOneWidget);
    expect(find.byType(VoiceSessionScreen, skipOffstage: false), findsNothing);
  });

  testWidgets('"Type instead" closes the mic and opens a text field', (tester) async {
    await openScreen(tester);
    await tester.tap(find.byKey(const Key('voice_session_type_toggle')));
    await tester.pumpAndSettle();
    expect(calls, contains('stopVoiceInput'));
    await tester.enterText(find.byKey(const Key('voice_session_type_field')), 'bye');
    await tester.tap(find.byKey(const Key('voice_session_type_send')));
    await tester.pumpAndSettle();
    expect(find.text('home'), findsOneWidget);
  });

  testWidgets('a conversation that is over before the screen shows closes it at once', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Text('home')));
    controller.voice.open(listen: false, typed: true);
    controller.voice.submit('bye', fromVoice: false);
    unawaited(tester.state<NavigatorState>(find.byType(Navigator)).push(voiceSessionRoute(controller)));
    await tester.pumpAndSettle();
    expect(find.byType(VoiceSessionScreen), findsNothing);
  });

  testWidgets('a request that arrives while the screen is open goes to that screen', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          connectivityChecker: () => Completer<bool>().future,
          startListening: true,
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byType(VoiceSessionScreen), findsOneWidget);

    pendingRequest = 'what is bluetooth';
    lifecycle(tester, [AppLifecycleState.inactive, AppLifecycleState.resumed]);
    await tester.pump();
    await tester.pump();
    expect(find.byType(VoiceSessionScreen, skipOffstage: false), findsOneWidget);
    expect(find.textContaining('what is bluetooth'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(seconds: 5));
  });
}
