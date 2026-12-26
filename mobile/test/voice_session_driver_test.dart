import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/saarthi_bridge.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/features/voice_session/voice_session_copy.dart';
import 'package:saarthi/features/voice_session/voice_session_driver.dart';
import 'package:saarthi/features/voice_session/voice_session_types.dart';

/// Answers the driver from scripts: what the mic hears, and what each request means.
class _FakeHost implements VoiceSessionHost {
  final List<String?> heard = [];
  final List<String?> heardOnDevice = [];
  final List<String> asked = [];
  final List<bool> ended = [];
  Future<VoiceReply> Function(String text, VoiceReplyProgress progress) onReply =
      (text, _) async => const VoiceReply(sentence: 'Okay.');
  bool online = true;
  int micOpened = 0;

  @override
  bool nextAnswerOnDevice = false;

  @override
  AppLanguage get language => AppLanguage.en;

  @override
  Future<bool> isOnline() async => online;

  @override
  Future<VoiceHeard?> hear() async {
    micOpened++;
    final said = heard.isEmpty ? null : heard.removeAt(0);
    return said == null ? null : VoiceHeard(text: said);
  }

  @override
  Future<String?> textOf(VoiceHeard heard) async => heard.text;

  @override
  Future<String?> hearOnDevice() async => heardOnDevice.isEmpty ? null : heardOnDevice.removeAt(0);

  @override
  Future<VoiceReply> reply(String text, {required bool fromVoice, required VoiceReplyProgress progress}) {
    asked.add(text);
    return onReply(text, progress);
  }

  @override
  void conversationEnded({required bool guideStarted}) => ended.add(guideStarted);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('ai.saarthi/host');
  late _FakeHost host;
  late VoiceSessionDriver driver;
  late List<MethodCall> calls;
  late bool mediaPlaying;

  List<String> spoken() =>
      [for (final c in calls.where((c) => c.method == 'speakAndWait')) (c.arguments as Map)['text'] as String];

  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 30; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
  }

  setUp(() {
    SettingsStore.current.value = const SaarthiSettings();
    host = _FakeHost();
    driver = VoiceSessionDriver(host);
    calls = [];
    mediaPlaying = false;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel, (call) async {
      calls.add(call);
      return call.method == 'isMediaPlaying' ? mediaPlaying : true;
    });
  });

  tearDown(() {
    driver.dispose();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(channel, null);
  });

  testWidgets('several turns run without a tap: answer, listen, guide, close', (tester) async {
    host.heard.addAll(['what is bluetooth', 'make whatsapp letters bigger']);
    var started = 0;
    host.onReply = (text, _) async => text.startsWith('what')
        ? const VoiceReply(sentence: 'It joins two devices.')
        : VoiceReply(sentence: 'Making them bigger.', launch: () async => ++started > 0);

    driver.open(listen: true);
    await settle(tester);

    expect(host.asked, ['what is bluetooth', 'make whatsapp letters bigger']);
    expect(spoken(), ['It joins two devices.', 'Making them bigger.']);
    expect(started, 1);
    expect(driver.closeRequested, isTrue);
    driver.end();
    expect(host.ended, [true], reason: 'a guide started, so the context is kept');
  });

  testWidgets('a short answer to the opening question is sent as a full request, once', (tester) async {
    host.heard.addAll(['YouTube', 'thank you for that']);
    driver.open(listen: true, question: 'Which app should I open?', shapeAnswer: (said) => 'Open $said');
    await settle(tester);
    expect(spoken().first, 'Which app should I open?');
    expect(host.asked, ['Open YouTube', 'thank you for that']);
  });

  testWidgets('an answer that got no reply is shaped again when repeated', (tester) async {
    host.heard.addAll(['YouTube', 'YouTube']);
    var tries = 0;
    host.onReply = (_, __) async => ++tries == 1 ? throw StateError('no reply') : const VoiceReply(sentence: 'Okay.');
    driver.open(listen: true, question: 'Which app should I open?', shapeAnswer: (said) => 'Open $said');
    await settle(tester);
    expect(host.asked, ['Open YouTube', 'Open YouTube']);
  });

  testWidgets('the shape of an old question is gone in the next conversation', (tester) async {
    driver.open(listen: false, shapeAnswer: (said) => 'Open $said');
    driver.end();
    driver.open(listen: false);
    driver.submit('hello', fromVoice: true);
    await settle(tester);
    expect(host.asked, ['hello']);
  });

  testWidgets('music playing keeps the mic closed after the answer', (tester) async {
    mediaPlaying = true;
    host.heard.addAll(['hello', 'this must not be recorded']);
    driver.open(listen: true);
    await settle(tester);
    expect(host.micOpened, 1);
    expect(driver.state.stage, VoiceSessionStage.idle);
  });

  testWidgets('a spoken yes starts the guide; a spoken no asks what else', (tester) async {
    var started = 0;
    host.onReply = (_, __) async => VoiceReply(
          sentence: 'Delete the chat?',
          choices: const ['Yes', 'No'],
          isYesNo: true,
          launch: () async => ++started > 0,
        );
    host.heard.addAll(['delete the chat', 'no']);
    driver.open(listen: true);
    await settle(tester);
    expect(started, 0);
    expect(spoken(), contains(voiceWhatInstead(AppLanguage.en)));

    host.heard.addAll(['delete the chat', 'yes']);
    driver.tapOrb();
    await settle(tester);
    expect(started, 1);
    expect(host.asked, ['delete the chat', 'delete the chat'], reason: 'yes and no are not new requests');
  });

  testWidgets('anything else said to a yes/no question is a new request', (tester) async {
    host.onReply = (text, _) async => text == 'delete the chat'
        ? VoiceReply(sentence: 'Delete it?', choices: const ['Yes', 'No'], isYesNo: true, launch: () async => true)
        : const VoiceReply(sentence: 'Okay.');
    host.heard.addAll(['delete the chat', 'open the camera']);
    driver.open(listen: true);
    await settle(tester);
    expect(host.asked, ['delete the chat', 'open the camera']);
  });

  testWidgets('"One moment" waits for the backend and never talks over a phone-side answer', (tester) async {
    final local = Completer<VoiceReply>();
    host.onReply = (_, __) => local.future;
    host.heard.add('I have chest pain');
    driver.open(listen: true);
    await settle(tester);
    expect(spoken(), isEmpty);
    local.complete(const VoiceReply(sentence: 'Okay.', alreadySpoken: true, isMedicine: true));
    await settle(tester);

    calls.clear();
    final remote = Completer<VoiceReply>();
    host.onReply = (_, progress) {
      progress.onBackendStart();
      return remote.future;
    };
    driver.submit('open whatsapp', fromVoice: true);
    await settle(tester);
    expect(spoken(), [voiceSessionCopy(AppLanguage.en).thinking]);
    remote.complete(const VoiceReply(sentence: 'Done.'));
    await settle(tester);
  });

  testWidgets('a medicine follow-up is heard on the phone only', (tester) async {
    host.nextAnswerOnDevice = true;
    host.heardOnDevice.add('the white one');
    host.onReply = (_, __) async {
      host.nextAnswerOnDevice = false;
      return const VoiceReply(sentence: 'At eight.', isMedicine: true);
    };
    driver.open(listen: true);
    await tester.pump(const Duration(milliseconds: 100));
    expect(host.asked, ['the white one']);
    expect(host.micOpened, 0);
    final line = calls.firstWhere((c) => c.method == 'speakAndWait');
    expect((line.arguments as Map)['deviceOnly'], isTrue);
    await settle(tester);
  });

  testWidgets('no internet shows the quick guides and does not record', (tester) async {
    host.online = false;
    driver.open(listen: true);
    await settle(tester);
    expect(driver.state.isOffline, isTrue);
    expect(host.micOpened, 0);

    var started = 0;
    driver.startPrepared(VoiceReply(sentence: 'Opening.', launch: () async => ++started > 0));
    await settle(tester);
    expect(started, 1);
  });

  testWidgets('a guide that cannot start shows the permission button', (tester) async {
    host.onReply = (_, __) async =>
        VoiceReply(sentence: 'Opening.', launch: () async => false, launchNeedsPermission: true);
    host.heard.add('open whatsapp');
    driver.open(listen: true);
    await settle(tester);
    expect(driver.state.permissionMissing, isTrue);
    expect(driver.closeRequested, isFalse);
    expect(spoken().last, voiceGuideNeedsPermission(AppLanguage.en));
  });

  testWidgets('a launch that throws is reported, not left hanging', (tester) async {
    host.onReply = (_, __) async => VoiceReply(sentence: 'Opening.', launch: () async => throw StateError('gone'));
    host.heard.add('open whatsapp');
    driver.open(listen: true);
    await settle(tester);
    expect(spoken(), contains(voiceCouldNotOpen(AppLanguage.en)));
  });

  testWidgets('a reply that arrives after closing starts nothing', (tester) async {
    final late = Completer<VoiceReply>();
    var started = 0;
    host.onReply = (_, __) => late.future;
    host.heard.add('open whatsapp');
    driver.open(listen: true);
    await tester.pump(const Duration(milliseconds: 100));
    driver.end();
    late.complete(VoiceReply(sentence: 'Opening.', launch: () async => ++started > 0));
    await settle(tester);
    expect(started, 0);
    expect(host.ended, [false]);
  });

  testWidgets('a request that fails asks to say it again', (tester) async {
    host.onReply = (_, __) async => throw StateError('boom');
    host.heard.add('open whatsapp');
    driver.open(listen: true);
    await settle(tester);
    expect(spoken().first, voiceSessionCopy(AppLanguage.en).sayAgain);
  });

  testWidgets('afterClose is handed over once', (tester) async {
    var opened = 0;
    host.onReply = (_, __) async =>
        VoiceReply(sentence: 'Opening medicines.', launch: () async => true, afterClose: () => opened++);
    driver.open(listen: false, typed: true);
    driver.submit('show my medicines', fromVoice: false);
    await settle(tester);
    driver.takeAfterClose()?.call();
    driver.takeAfterClose()?.call();
    expect(opened, 1);
    expect(spoken(), isEmpty, reason: 'typed requests are answered silently');
  });
}
