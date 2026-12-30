import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/action_mode_widgets.dart';
import 'package:saarthi/features/voice_session/voice_session_driver.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _FakeApi extends SaarthiBackendApi {
  _FakeApi({this.base = 'http://server.test'});

  final String? base;
  int planned = 0;

  @override
  String? get activeBase => base;

  @override
  String? get deviceJwt => base == null ? null : 'jwt';

  @override
  Future<void> prewarmSession(AppLanguage lang) async {}

  int renewed = 0;

  @override
  Future<void> renewSession(AppLanguage lang) async => renewed++;

  @override
  Future<GuidancePlan> sendUtterance(String message, AppLanguage lang) async {
    planned++;
    return GuidancePlan(
        replyText: 'Ready.',
        appPackage: 'com.whatsapp',
        steps: const [],
        isLiveAgent: true,
        launchTargetOnStart: true,
        goal: 'Goal of $message',
      );
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  late List<MethodCall> calls;
  late List<bool> consentWrites;

  /// Requests the phone can do without a server.
  late Set<String> knownOnPhone;

  void availableWith({bool consent = false}) {
    ActionMode.readStatus = () async => {'available': true, 'consent': consent};
  }

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    ActionMode.reset();
    calls = [];
    consentWrites = [];
    knownOnPhone = {};
    ActionMode.writeConsent = (g) async {
      consentWrites.add(g);
      return true;
    };
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async {
        calls.add(call);
        final args = call.arguments;
        if (call.method == 'actionKnows') return knownOnPhone.contains((args as Map)['goal']);
        if (call.method == 'actionStart' && (args as Map)['localOnly'] == true) return knownOnPhone.contains(args['goal']);
        return call.method != 'handleVoiceCommand';
      },
    );
  });

  tearDown(ActionMode.reset);

  group('ActionMode state', () {
    test('guide build: nothing is available and nothing can be chosen', () async {
      ActionMode.readStatus = () async => null;
      await ActionMode.refresh();
      expect(ActionMode.available.value, isFalse);
      expect(ActionMode.select(AssistMode.action), isFalse);
      expect(ActionMode.active, isFalse);
    });

    test('consent is off by default; action cannot be chosen without it', () async {
      availableWith();
      await ActionMode.refresh();
      expect(ActionMode.available.value, isTrue);
      expect(ActionMode.consent.value, isFalse);
      expect(ActionMode.select(AssistMode.action), isFalse);
      expect(ActionMode.mode.value, AssistMode.guide);
    });

    test('granting turns action on; revoking returns to guide and tells native code', () async {
      availableWith();
      await ActionMode.refresh();
      expect(await ActionMode.setConsent(true), isTrue);
      expect(ActionMode.active, isTrue);
      await ActionMode.setConsent(false);
      expect(ActionMode.active, isFalse);
      expect(ActionMode.mode.value, AssistMode.guide);
      expect(consentWrites, [true, false]);
    });

    test('the mode starts as guide even when consent was given before', () async {
      availableWith(consent: true);
      await ActionMode.refresh();
      expect(ActionMode.consent.value, isTrue);
      expect(ActionMode.mode.value, AssistMode.guide);
      expect(ActionMode.select(AssistMode.action), isTrue);
    });

    test('disclosure is written in all six languages', () {
      for (final lang in AppLanguage.values) {
        expect(ActionModeDisclosure.body(lang), isNotEmpty);
        if (lang != AppLanguage.en) {
          expect(ActionModeDisclosure.body(lang), isNot(ActionModeDisclosure.body(AppLanguage.en)));
          expect(ActionModeDisclosure.actionLabel(lang), isNot(ActionModeDisclosure.actionLabel(AppLanguage.en)));
        }
      }
    });
  });

  group('Guide | Action toggle', () {
    Widget host() => const MaterialApp(home: Scaffold(body: ActionModeToggle(lang: AppLanguage.en)));

    testWidgets('hidden in the guide build', (tester) async {
      await tester.pumpWidget(host());
      expect(find.byKey(const Key('action_mode_toggle')), findsNothing);
    });

    testWidgets('choosing Action asks first; "Not now" keeps guide mode', (tester) async {
      availableWith();
      await ActionMode.refresh();
      await tester.pumpWidget(host());
      expect(find.byKey(const Key('action_mode_toggle')), findsOneWidget);
      await tester.tap(find.text('Action'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('action_consent_dialog')), findsOneWidget);
      await tester.tap(find.byKey(const Key('action_consent_not_now')));
      await tester.pumpAndSettle();
      expect(ActionMode.mode.value, AssistMode.guide);
      expect(consentWrites, isEmpty);
    });

    testWidgets('"I agree" turns action mode on', (tester) async {
      availableWith();
      await ActionMode.refresh();
      await tester.pumpWidget(host());
      await tester.tap(find.text('Action'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('action_consent_agree')));
      await tester.pumpAndSettle();
      expect(ActionMode.mode.value, AssistMode.action);
      expect(consentWrites, [true]);
    });

    testWidgets('Guide leaves action mode and keeps the consent', (tester) async {
      availableWith();
      await ActionMode.refresh();
      await ActionMode.setConsent(true);
      expect(ActionMode.mode.value, AssistMode.action);
      await tester.pumpWidget(host());
      for (final half in ['mode_guide', 'mode_action']) {
        expect(tester.getSize(find.byKey(Key(half))).height, greaterThanOrEqualTo(48));
      }
      await tester.tap(find.byKey(const Key('mode_guide')));
      await tester.pumpAndSettle();
      expect(ActionMode.mode.value, AssistMode.guide);
      expect(ActionMode.consent.value, isTrue, reason: 'leaving the mode does not withdraw consent');
    });
  });

  group('starting a task', () {
    final progress = VoiceReplyProgress(onLocalLine: (_, {bool isMedicine = false}) {}, onBackendStart: () {});
    const plan = GuidancePlan(replyText: 'Ready.', appPackage: 'com.whatsapp', steps: []);

    test('guide mode starts ordinary guidance', () async {
      final controller = ConversationController(backendApi: _FakeApi());
      var actionStarts = 0;
      ActionMode.startRun = (g, l, u, j, v) async => ++actionStarts > 0;
      await controller.reply('send good morning to Ravi', fromVoice: true, progress: progress);
      await controller.startFloatingGuidance(plan);
      expect(actionStarts, 0);
      expect(calls.where((c) => c.method == 'startGuidance'), hasLength(1));
    });

    test('action mode hands the user\'s own words to the phone and does not guide', () async {
      availableWith(consent: true);
      await ActionMode.refresh();
      ActionMode.select(AssistMode.action);
      final api = _FakeApi();
      final controller = ConversationController(backendApi: api);
      final goals = <String>[];
      ActionMode.startRun = (g, l, u, j, v) async {
        goals.add(g);
        return true;
      };
      final reply = await controller.reply('send good morning to Ravi', fromVoice: true, progress: progress);
      expect(goals, isEmpty, reason: 'the run starts when the voice screen launches it');
      expect(reply.sentence, "I'll do that for you.");
      expect(await reply.launch!(), isTrue);
      expect(goals, ['send good morning to Ravi']);
      expect(api.planned, 0, reason: 'a guide plan (or its question) must never hold back an action run');
      expect(calls.where((c) => c.method == 'startGuidance'), isEmpty);
    });

    test('with no connection nothing is started, and Saarthi says so instead of guiding', () async {
      availableWith(consent: true);
      await ActionMode.refresh();
      ActionMode.select(AssistMode.action);
      var actionStarts = 0;
      ActionMode.startRun = (g, l, u, j, v) async => ++actionStarts > 0;
      final api = _FakeApi(base: null);
      final controller = ConversationController(backendApi: api);
      final reply = await controller.reply('send good morning to Ravi', fromVoice: true, progress: progress);
      expect(await reply.launch!(), isFalse);
      expect(actionStarts, 0);
      expect(api.planned, 0, reason: 'an offline guide only opens the app, then claims the task is done');
      expect(calls.where((c) => c.method == 'startGuidance'), isEmpty);
      expect(reply.failureSentence!(), contains('have not done anything'));
    });

    test('if the run cannot start, Saarthi guides instead', () async {
      availableWith(consent: true);
      await ActionMode.refresh();
      ActionMode.select(AssistMode.action);
      ActionMode.startRun = (g, l, u, j, v) async => false;
      final controller = ConversationController(backendApi: _FakeApi());
      final reply = await controller.reply('send good morning to Ravi', fromVoice: true, progress: progress);
      expect(await reply.launch!(), isTrue);
      expect(calls.where((c) => c.method == 'startGuidance'), hasLength(1));
    });

    group('guide mode on the action loop', () {
      Future<void> loopOn() async {
        ActionMode.readStatus = () async => {'available': true, 'consent': false, 'guideLoop': true};
        await ActionMode.refresh();
      }

      test('needs no consent and makes no plan first', () async {
        await loopOn();
        final goals = <String>[];
        ActionMode.startGuide = (g, l, u, j) async {
          goals.add(g);
          return true;
        };
        final api = _FakeApi();
        final reply = await ConversationController(backendApi: api).reply('turn on bluetooth', fromVoice: true, progress: progress);
        expect(reply.sentence, "I'll show you how.");
        expect(await reply.launch!(), isTrue);
        expect(goals, ['turn on bluetooth']);
        expect(api.planned, 0);
      });

      test('the old guide is used when the loop is switched off or cannot start', () async {
        ActionMode.startGuide = (g, l, u, j) async => false;
        final off = _FakeApi();
        await ConversationController(backendApi: off).reply('turn on bluetooth', fromVoice: true, progress: progress);
        expect(off.planned, 1);
        await loopOn();
        final failed = _FakeApi();
        final reply = await ConversationController(backendApi: failed).reply('turn on bluetooth', fromVoice: true, progress: progress);
        expect(await reply.launch!(), isTrue);
        expect(failed.planned, 1);
        expect(calls.where((c) => c.method == 'startGuidance'), hasLength(1));
      });

      test('a greeting or a question mark does not send a request to the old guide', () async {
        await loopOn();
        final goals = <String>[];
        ActionMode.startGuide = (g, l, u, j) async {
          goals.add(g);
          return true;
        };
        final api = _FakeApi();
        for (final said in ['Hey, open YouTube', 'Hi, turn on the torch', 'Turn on Bluetooth?']) {
          final reply = await ConversationController(backendApi: api).reply(said, fromVoice: true, progress: progress);
          await reply.launch!();
        }
        expect(goals, ['open YouTube', 'turn on the torch', 'Turn on Bluetooth?']);
        expect(api.planned, 0);
      });

      test('a question that needs a page to be shown is guided by the loop, not by the old guide', () async {
        await loopOn();
        final goals = <String>[];
        ActionMode.startGuide = (g, l, u, j) async {
          goals.add(g);
          return true;
        };
        final reply = await ConversationController(backendApi: _FakeApi())
            .reply('What will the weather be tomorrow?', fromVoice: true, progress: progress);
        expect(await reply.launch!(), isTrue);
        expect(goals, ['What will the weather be tomorrow?']);
        expect(calls.where((c) => c.method == 'startGuidance'), isEmpty);
      });

      test('a question is answered, not guided; "how do I" is guided', () async {
        await loopOn();
        final api = _FakeApi();
        final controller = ConversationController(backendApi: api);
        await controller.reply('who is the prime minister of Japan', fromVoice: true, progress: progress);
        expect(api.planned, 1);
        expect(calls.where((c) => c.method == 'actionStop'), hasLength(1), reason: 'a waiting guide must not talk over the answer');
        await controller.reply('What Android version is my phone?', fromVoice: true, progress: progress);
        expect(api.planned, 1, reason: 'the phone has a page that shows it');
        await controller.reply('how do I turn on the torch?', fromVoice: true, progress: progress);
        expect(api.planned, 1);
      });

      test('what the phone can do alone starts there, without a session, whatever was asked before', () async {
        await loopOn();
        knownOnPhone = {'what is 25 times 4'};
        ActionMode.startGuide = (g, l, u, j) async => fail('no server is needed');
        final api = _FakeApi();
        final reply = await ConversationController(backendApi: api).reply('what is 25 times 4', fromVoice: true, progress: progress);
        expect(await reply.launch!(), isTrue);
        expect(api.planned, 0);
        expect(api.renewed, 0);
      });

      test('a run over the server starts with a session the server accepts', () async {
        await loopOn();
        ActionMode.startGuide = (g, l, u, j) async => true;
        final api = _FakeApi();
        final reply = await ConversationController(backendApi: api).reply('open YouTube', fromVoice: true, progress: progress);
        expect(await reply.launch!(), isTrue);
        expect(api.renewed, 1);
      });
    });
  });
}
