import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/voice_session/voice_session_driver.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _FakeApi extends SaarthiBackendApi {
  @override
  Future<GuidancePlan> sendUtterance(String message, AppLanguage lang) async => GuidancePlan(
        replyText: 'Ready.',
        appPackage: 'com.whatsapp',
        steps: const [],
        isLiveAgent: true,
        launchTargetOnStart: true,
        goal: 'Goal of $message',
      );
}

class _AskingApi extends SaarthiBackendApi {
  @override
  Future<GuidancePlan> sendUtterance(String message, AppLanguage lang) async => const GuidancePlan(
        replyText: 'In which app?',
        appPackage: null,
        steps: [],
        chips: ['WhatsApp', 'Whole phone'],
      );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  late List<MethodCall> calls;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    calls = [];
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async {
        calls.add(call);
        return call.method != 'handleVoiceCommand';
      },
    );
  });

  test('a lesson id belongs to its own request only', () async {
    final controller = ConversationController(backendApi: _FakeApi());
    final progress = VoiceReplyProgress(onLocalLine: (_, {bool isMedicine = false}) {}, onBackendStart: () {});
    const plan = GuidancePlan(replyText: 'Ready.', appPackage: null, steps: []);

    Future<Object?> taskIdAfter(String request) async {
      await controller.reply(request, fromVoice: true, progress: progress);
      await controller.startFloatingGuidance(plan);
      return (calls.lastWhere((c) => c.method == 'startGuidance').arguments as Map)['taskId'];
    }

    controller.setTask(taskId: 'lesson_1', taskTitle: 'Video call');
    expect(await taskIdAfter('make a video call to my daughter please'), 'lesson_1');
    expect(await taskIdAfter('now make the letters bigger on this phone'), isNull);
  });

  test('the phone gets the request in the user\'s own words, apart from the "done" text', () async {
    final controller = ConversationController(backendApi: _FakeApi());
    final progress = VoiceReplyProgress(onLocalLine: (_, {bool isMedicine = false}) {}, onBackendStart: () {});
    const plan = GuidancePlan(replyText: 'Ready.', appPackage: null, steps: [], completionText: 'Done!');
    await controller.reply('change the screen timeout', fromVoice: true, progress: progress);
    await controller.startFloatingGuidance(plan);
    final args = calls.lastWhere((c) => c.method == 'startGuidance').arguments as Map;
    expect(args['userRequest'], 'change the screen timeout');
    expect(args['completionText'], 'Done!');
  });

  test('an answer to a question adds to the request instead of replacing it', () async {
    final controller = ConversationController(backendApi: _AskingApi());
    final progress = VoiceReplyProgress(onLocalLine: (_, {bool isMedicine = false}) {}, onBackendStart: () {});
    const plan = GuidancePlan(replyText: 'Ready.', appPackage: null, steps: []);

    await controller.reply('make the letters bigger please', fromVoice: true, progress: progress);
    await controller.reply('in the chat app', fromVoice: true, progress: progress);
    await controller.startFloatingGuidance(plan);
    final args = calls.lastWhere((c) => c.method == 'startGuidance').arguments as Map;
    expect(args['userRequest'], 'make the letters bigger please (in the chat app)');
  });

  test('a new request after a question is not taken for its answer', () async {
    final controller = ConversationController(backendApi: _AskingApi());
    final progress = VoiceReplyProgress(onLocalLine: (_, {bool isMedicine = false}) {}, onBackendStart: () {});
    const plan = GuidancePlan(replyText: 'Ready.', appPackage: null, steps: []);
    Future<Object?> requestAfter(String said) async {
      await controller.reply(said, fromVoice: true, progress: progress);
      await controller.startFloatingGuidance(plan);
      return (calls.lastWhere((c) => c.method == 'startGuidance').arguments as Map)['userRequest'];
    }

    await controller.reply('who is the president', fromVoice: true, progress: progress);
    expect(await requestAfter('turn on bluetooth'), 'turn on bluetooth');
    expect(await requestAfter('open WhatsApp'), 'turn on bluetooth (open WhatsApp)', reason: 'one of the choices');
    expect(await requestAfter('வைஃபை ஆன் செய்'), 'வைஃபை ஆன் செய்', reason: 'the same question came twice');
    controller.conversationEnded(guideStarted: false);
    expect(await requestAfter('the letters'), 'the letters');
  });
}
