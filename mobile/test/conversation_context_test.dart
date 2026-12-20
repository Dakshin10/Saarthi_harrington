import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/core/conversation_context.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _answer = GuidancePlan(replyText: 'ok', appPackage: null, steps: []);
const _task = GuidancePlan(
  replyText: 'ok',
  appPackage: 'com.whatsapp',
  steps: [],
  isLiveAgent: true,
  goal: 'Make WhatsApp letters bigger',
);

void main() {
  final now = DateTime(2026, 1, 1, 9);

  test('keeps the last three requests and the last task', () {
    var context = const ConversationContext().after('make letters bigger', plan: _task, now: now);
    for (final text in ['one', 'two', 'three']) {
      context = context.after(text, plan: _answer, now: now);
    }
    expect(context.toJson(now), {
      'recent_requests': ['one', 'two', 'three'],
      'previous_goal': 'Make WhatsApp letters bigger',
      'previous_app': 'com.whatsapp',
    });
  });

  test('masks numbers and trims long text', () {
    final context = const ConversationContext()
        .after('call 98765 43210 now', plan: _answer, now: now)
        .after('x' * 500, plan: _answer, now: now);
    expect(context.requests.first, 'call [num] now');
    expect(context.requests.last, hasLength(120));
  });

  test('is forgotten after ten minutes', () {
    final old = const ConversationContext().after('make letters bigger', plan: _task, now: now);
    final later = now.add(const Duration(minutes: 11));
    expect(old.toJson(later), isEmpty);
    expect(old.after('hello', plan: _answer, now: later).previousGoal, isNull);
  });

  group('sent to the backend', () {
    TestWidgetsFlutterBinding.ensureInitialized();
    late List<Map<String, dynamic>> sessions;
    late SaarthiBackendApi api;

    setUp(() {
      SharedPreferences.setMockInitialValues({});
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(const MethodChannel('ai.saarthi/host'), (_) async => null);
      sessions = [];
      api = SaarthiBackendApi(
        isEmulatorOverride: false,
        client: MockClient((request) async {
          final path = request.url.path;
          if (path.endsWith('/devices/register')) return http.Response('{"device_token":"t"}', 201);
          if (path.endsWith('/v1/sessions')) {
            sessions.add(jsonDecode(request.body) as Map<String, dynamic>);
            return http.Response('{"session_id":"s${sessions.length}"}', 201);
          }
          if (path.endsWith('/events')) {
            return http.Response(
              jsonEncode({
                'app_package': 'com.whatsapp',
                'directive': {'caption_text': 'Ready', 'speech_text': 'Ready'},
                'high_level_plan': ['Open WhatsApp', 'Tap Settings'],
              }),
              200,
            );
          }
          return http.Response('{"status":"ok","checks":{"db":"ok","llm":"ok"}}', 200);
        }),
      );
    });

    test('the session after a guide knows what came before', () async {
      await api.sendUtterance('make whatsapp letters bigger', AppLanguage.en);
      await api.sendUtterance('even bigger', AppLanguage.en);
      expect(sessions.first.containsKey('recent_requests'), isFalse);
      expect(sessions.last['recent_requests'], ['make whatsapp letters bigger']);
      expect(sessions.last['previous_app'], 'com.whatsapp');
    });

    test('a finished conversation leaves nothing behind', () async {
      await api.sendUtterance('make whatsapp letters bigger', AppLanguage.en);
      api.clearConversationContext();
      await api.sendUtterance('hello', AppLanguage.en);
      expect(sessions, hasLength(2));
      expect(sessions.last.containsKey('recent_requests'), isFalse);
      expect(sessions.last.containsKey('previous_goal'), isFalse);
    });
  });
}
