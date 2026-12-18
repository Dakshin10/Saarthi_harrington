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
}
