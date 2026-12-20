import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/home_conversation.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/main/voice_interaction_view.dart';
import 'package:saarthi/features/voice_session/voice_session_types.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The conversation page the microphone opens on the main screen: starting, stopping, the
/// background, typing, and cards above it.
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
    // The online check never answers, so the conversation stays in "Listening".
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

  Future<void> startTalking(WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(home: MainScreen(accessibilityEnabled: true, familyPolling: false, controller: controller)),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('primary_action')));
    await tester.pumpAndSettle();
    expect(find.byType(HomeConversation), findsOneWidget);
  }

  testWidgets('the microphone opens the conversation page in place, without pushing a route', (tester) async {
    await startTalking(tester);
    expect(find.byType(VoiceInteractionView), findsOneWidget);
    expect(find.text('Listening…'), findsOneWidget);
    expect(find.byKey(const Key('voice_mic_btn')), findsOneWidget);
    expect(find.byKey(const Key('main_medicines_card')), findsNothing);
    expect(tester.state<NavigatorState>(find.byType(Navigator)).canPop(), isFalse);
  });

  testWidgets('the back arrow on the conversation page returns home and ends the conversation', (tester) async {
    await startTalking(tester);
    await tester.tap(find.byKey(const Key('voice_session_back')));
    await tester.pumpAndSettle();
    expect(controller.voice.isOpen, isFalse);
    expect(find.byKey(const Key('primary_action')), findsOneWidget);
  });

  testWidgets('the close button stops the mic and the voice', (tester) async {
    await startTalking(tester);
    await tester.tap(find.byKey(const Key('voice_session_close')));
    await tester.pumpAndSettle();
    expect(find.byType(HomeConversation), findsNothing);
    expect(find.byKey(const Key('main_medicines_card')), findsOneWidget);
    expect(calls, containsAll(['stopVoiceInput', 'stopSpeaking']));
    expect(controller.voice.isOpen, isFalse);
  });

  testWidgets('the back gesture ends the conversation and stays on the main screen', (tester) async {
    await startTalking(tester);
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(controller.voice.isOpen, isFalse);
    expect(calls, contains('stopVoiceInput'));
    expect(find.byType(MainScreen), findsOneWidget);
  });

  testWidgets('a permission dialog (inactive) does not end it, the background does', (tester) async {
    await startTalking(tester);
    lifecycle(tester, [AppLifecycleState.inactive]);
    await tester.pump();
    expect(controller.voice.isOpen, isTrue);
    lifecycle(tester, [AppLifecycleState.hidden]);
    await tester.pump();
    expect(controller.voice.isOpen, isFalse);
    lifecycle(tester, [AppLifecycleState.inactive, AppLifecycleState.resumed]);
    await tester.pumpAndSettle();
    expect(find.byType(HomeConversation), findsNothing);
  });

  testWidgets('going to the background never removes a card shown on top', (tester) async {
    await startTalking(tester);
    unawaited(tester
        .state<NavigatorState>(find.byType(Navigator))
        .push(MaterialPageRoute<void>(builder: (_) => const Text('emergency card'))));
    await tester.pumpAndSettle();
    lifecycle(tester, [
      AppLifecycleState.inactive,
      AppLifecycleState.hidden,
      AppLifecycleState.inactive,
      AppLifecycleState.resumed,
    ]);
    await tester.pumpAndSettle();
    expect(find.text('emergency card'), findsOneWidget);
    expect(controller.voice.isOpen, isFalse);
  });

  testWidgets('the keyboard button closes the open mic and keeps the conversation', (tester) async {
    await startTalking(tester);
    await tester.tap(find.byKey(const Key('voice_keyboard_btn')));
    await tester.pumpAndSettle();
    expect(calls, contains('stopVoiceInput'));
    expect(controller.voice.isOpen, isTrue);
    expect(controller.voice.state.isMicOpen, isFalse);
    await tester.enterText(find.byKey(const Key('voice_type_field')), 'what is bluetooth');
    await tester.tap(find.byKey(const Key('voice_send_btn')));
    await tester.pump();
    expect(find.textContaining('what is bluetooth'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(seconds: 5));
  });

  test('the transcript keeps earlier turns and never gives an old answer to a new request', () {
    final t = ConversationTranscript();
    t.update(const VoiceSessionState(userCaption: 'open whatsapp', promptText: 'Opening WhatsApp.'));
    expect(t.current!.reply, 'Opening WhatsApp.');
    t.update(const VoiceSessionState(userCaption: 'call Ravi', promptText: 'Opening WhatsApp.'));
    expect(t.turns, hasLength(2));
    expect(t.current!.said, 'call Ravi');
    expect(t.current!.reply, isEmpty);
    t.update(const VoiceSessionState(userCaption: 'call Ravi', promptText: 'Calling Ravi.'));
    expect(t.current!.reply, 'Calling Ravi.');
    expect(t.earlier.single.reply, 'Opening WhatsApp.');
  });

  testWidgets('a request that arrives during a conversation joins it', (tester) async {
    await startTalking(tester);
    pendingRequest = 'what is bluetooth';
    lifecycle(tester, [AppLifecycleState.inactive, AppLifecycleState.resumed]);
    await tester.pump();
    await tester.pump();
    expect(find.byType(HomeConversation), findsOneWidget);
    expect(find.textContaining('what is bluetooth'), findsOneWidget);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(seconds: 5));
  });
}
