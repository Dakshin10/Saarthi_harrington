import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/home_conversation.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The conversation on the main screen: starting, stopping, the background, and cards above it.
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

  testWidgets('the microphone listens on the main screen, without opening another page', (tester) async {
    await startTalking(tester);
    expect(find.text('Listening…'), findsOneWidget);
    expect(find.byKey(const Key('main_type_field')), findsOneWidget);
    expect(tester.state<NavigatorState>(find.byType(Navigator)).canPop(), isFalse);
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

  testWidgets('typing in the box closes the open mic', (tester) async {
    await startTalking(tester);
    await tester.ensureVisible(find.byKey(const Key('main_type_field')));
    await tester.enterText(find.byKey(const Key('main_type_field')), 'open');
    await tester.pumpAndSettle();
    expect(calls, contains('stopVoiceInput'));
    expect(controller.voice.isOpen, isFalse);
    expect(find.text('open'), findsOneWidget);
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
