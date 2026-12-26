import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/voice_session/voice_session_copy.dart';
import 'package:saarthi/features/voice_session/voice_session_machine.dart';
import 'package:saarthi/features/voice_session/voice_session_phrases.dart';

final _copy = voiceSessionCopy(AppLanguage.en);

VoiceSessionTransition _step(VoiceSessionState s, VoiceSessionEvent e) => VoiceSessionMachine.reduce(s, e, _copy);

VoiceSessionState _run(List<VoiceSessionEvent Function(int turn)> events, {VoiceSessionState? from}) =>
    events.fold(from ?? const VoiceSessionState(), (s, e) => _step(s, e(s.turnId)).state);

T _effect<T extends VoiceSessionEffect>(VoiceSessionTransition t) => t.effects.whereType<T>().single;

void main() {
  final listening = _run([(_) => const SessionOpened()]);
  VoiceSessionState asked(String text) => _run([(t) => SpeechHeard(t, text)], from: listening);

  group('the loop', () {
    test('opening listens at once; typed opening does not', () {
      final t = _step(const VoiceSessionState(), const SessionOpened());
      expect(t.state.stage, VoiceSessionStage.listening);
      expect(_effect<StartListening>(t).turnId, t.state.turnId);
      expect(_step(const VoiceSessionState(), const SessionOpened(typedMode: true)).effects, isEmpty);
    });

    test('after any answer, question or not, the mic opens again after a short gap', () {
      final s = asked('what is bluetooth');
      final spoken = _step(s, ReplyReady(turnId: s.turnId, sentence: 'It joins two devices.'));
      expect(spoken.state.stage, VoiceSessionStage.speaking);
      final done = _step(spoken.state, SpeechFinished(spoken.state.turnId));
      expect(done.state.stage, VoiceSessionStage.listening);
      expect(_effect<StartListening>(done).delay, VoiceSessionMachine.postSpeechMicDelay);
    });

    test('never listens while speaking', () {
      final s = asked('hello');
      final spoken = _step(s, ReplyReady(turnId: s.turnId, sentence: 'Hi.'));
      expect(spoken.effects.whereType<StartListening>(), isEmpty);
    });

    test('a ready guide is spoken first, then launched, then the screen closes', () {
      final s = asked('whatsapp letters small');
      final spoken = _step(s, ReplyReady(turnId: s.turnId, sentence: 'Making it bigger. Six steps follow.', hasGuide: true));
      expect(spoken.state.promptText, 'Making it bigger.');
      final launch = _step(spoken.state, SpeechFinished(spoken.state.turnId));
      expect(launch.state.stage, VoiceSessionStage.launching);
      final started = _step(launch.state, GuideLaunchResult(launch.state.turnId, started: true));
      expect(started.effects, contains(isA<CloseVoiceScreen>()));
    });

    test('a guide that cannot start says why and shows the permission button, mic closed', () {
      final s = asked('open whatsapp');
      final launch = _step(s, ReplyReady(turnId: s.turnId, sentence: '', hasGuide: true, speakReply: false));
      final failed = _step(
        launch.state,
        GuideLaunchResult(launch.state.turnId, started: false, needsPermission: true, failureSentence: 'Need permission.'),
      );
      expect(failed.state.permissionMissing, isTrue);
      expect(_effect<SpeakLine>(failed).text, 'Need permission.');
      final after = _step(failed.state, SpeechFinished(failed.state.turnId));
      expect(after.state.stage, VoiceSessionStage.idle);
      expect(after.effects, isEmpty);
    });

    test('keepListening off, or music playing, means one turn', () {
      final once = _run([(_) => const SessionOpened(keepListening: false), (t) => SpeechHeard(t, 'hello')]);
      final s = _run([(t) => ReplyReady(turnId: t, sentence: 'Hi.'), (t) => SpeechFinished(t)], from: once);
      expect(s.stage, VoiceSessionStage.idle);
      final music = _run(
        [(t) => ReplyReady(turnId: t, sentence: 'Hi.'), (t) => SpeechFinished(t, mediaPlaying: true)],
        from: asked('hello'),
      );
      expect(music.stage, VoiceSessionStage.idle);
    });
  });

  group('opened with a question', () {
    const question = 'Which app should I open?';
    final asking = _step(const VoiceSessionState(), const SessionOpened(question: question, keepListening: false));

    test('the question is spoken and shown, with the microphone closed', () {
      expect(asking.state.stage, VoiceSessionStage.speaking);
      expect(asking.state.promptText, question);
      expect(_effect<SpeakLine>(asking).text, question);
      expect(asking.effects.whereType<StartListening>(), isEmpty);
    });

    test('it listens afterwards, also with keep listening off or music playing', () {
      final t = _step(asking.state, SpeechFinished(asking.state.turnId, mediaPlaying: true));
      expect(t.state.stage, VoiceSessionStage.listening);
      expect(_effect<StartListening>(t).delay, VoiceSessionMachine.postSpeechMicDelay);
    });

    test('silence asks the same question once more, then stops', () {
      final quiet = _step(_run([(t) => SpeechFinished(t)], from: asking.state), SilenceHeard(asking.state.turnId + 1));
      expect(_effect<SpeakLine>(quiet).text, question);
      final again = _run([(t) => SpeechFinished(t), (t) => SilenceHeard(t)], from: quiet.state);
      expect(again.stage, VoiceSessionStage.ended);
    });

    test('once answered, the usual rules are back', () {
      final s = _run([
        (t) => SpeechFinished(t),
        (t) => SpeechHeard(t, 'YouTube'),
        (t) => ReplyReady(turnId: t, sentence: 'Okay.'),
        (t) => SpeechFinished(t),
      ], from: asking.state);
      expect(s.stage, VoiceSessionStage.idle);
    });
  });

  group('what Saarthi says', () {
    const long = 'This message looks like fraud. Do not share the code. Call your bank on the number on your card.';

    test('answers and warnings are spoken and shown whole', () {
      final s = asked('they want my code');
      final t = _step(s, ReplyReady(turnId: s.turnId, sentence: long));
      expect(_effect<SpeakLine>(t).text, long);
      expect(t.state.promptText, long);
    });

    test('medicine answers are whole and use only the phone voice', () {
      final s = asked('which tablet');
      final t = _step(s, ReplyReady(turnId: s.turnId, sentence: long, isMedicine: true));
      expect(_effect<SpeakLine>(t).deviceOnly, isTrue);
      expect(_effect<SpeakLine>(t).text, long);
    });

    test('"One moment" is said once, and never when the user typed', () {
      final s = asked('hello');
      final slow = _step(s, ThinkingSlow(s.turnId));
      expect(_effect<SpeakLine>(slow).text, _copy.thinking);
      expect(_step(slow.state, ThinkingSlow(s.turnId)).effects, isEmpty);
      final typed = _run([(_) => const TextSubmitted('hello')], from: listening);
      expect(_step(typed, ThinkingSlow(typed.turnId)).effects, isEmpty);
    });

    test('a line the phone is already saying stops the "One moment" timer and is not repeated', () {
      final s = asked('which tablet');
      final line = _step(s, LocalLineStarted(s.turnId, 'The white one.', isMedicine: true));
      expect(line.state.stage, VoiceSessionStage.speaking);
      expect(line.effects, contains(isA<CancelTimers>()));
      final done = _step(line.state, ReplyReady(turnId: s.turnId, sentence: 'The white one.', speakReply: false));
      expect(done.effects.whereType<SpeakLine>(), isEmpty);
      expect(done.state.stage, VoiceSessionStage.listening);
    });
  });

  group('silence and misunderstanding', () {
    test('first silence prompts once, second ends without a word', () {
      final first = _step(listening, SilenceHeard(listening.turnId));
      expect(_effect<SpeakLine>(first).text, _copy.firstSilence);
      final again = _step(first.state, SpeechFinished(first.state.turnId)).state;
      final second = _step(again, SilenceHeard(again.turnId));
      expect(second.state.stage, VoiceSessionStage.ended);
      expect(second.effects.whereType<SpeakLine>(), isEmpty);
      expect(second.effects.whereType<CloseVoiceScreen>(), isEmpty, reason: 'the orb shows "Tap to talk"');
    });

    test('silence on a question asks the same question again and keeps the buttons', () {
      final s = asked('delete chat');
      final question = _run([
        (t) => ReplyReady(turnId: t, sentence: 'Delete it?', choices: const ['Yes', 'No'], isYesNo: true),
        (t) => SpeechFinished(t),
      ], from: s);
      final t = _step(question, SilenceHeard(question.turnId));
      expect(_effect<SpeakLine>(t).text, 'Delete it?');
      expect(t.state.choices, ['Yes', 'No']);
    });

    test('after two misunderstandings three suggestions appear', () {
      final once = _step(listening, NotUnderstood(listening.turnId));
      expect(once.state.promptText, _copy.sayAgain);
      expect(once.state.choices, isEmpty);
      final again = _step(once.state, SpeechFinished(once.state.turnId)).state;
      final twice = _step(again, NotUnderstood(again.turnId)).state;
      expect(twice.choices, hasLength(3));
      expect(twice.promptText, _copy.pickOne);
    });
  });

  group('interrupting', () {
    test('tapping the orb while Saarthi speaks stops the voice and listens', () {
      final s = asked('hello');
      final speaking = _step(s, ReplyReady(turnId: s.turnId, sentence: 'A long answer.')).state;
      final t = _step(speaking, const OrbTapped());
      expect(t.effects, contains(isA<StopSpeaking>()));
      expect(t.state.stage, VoiceSessionStage.listening);
      expect(_step(t.state, SpeechFinished(speaking.turnId)).state, same(t.state));
    });

    test('tapping while listening means "I have finished"', () {
      expect(_step(listening, const OrbTapped()).effects.single, isA<StopListening>());
    });

    test('late replies of an older turn do nothing', () {
      final s = asked('open whatsapp');
      final ended = _step(s, const SessionEnded()).state;
      final t = _step(ended, ReplyReady(turnId: s.turnId, sentence: 'x', hasGuide: true));
      expect(t.state, same(ended));
      expect(t.effects, isEmpty);
    });

    test('a button still works while the mic is open again', () {
      final question = _run([
        (t) => ReplyReady(turnId: t, sentence: 'Where?', choices: const ['WhatsApp', 'Phone']),
        (t) => SpeechFinished(t),
        (_) => const OrbTapped(),
        (_) => const OrbTapped(),
      ], from: asked('letters small'));
      final t = _step(question, const ChoiceTapped(1, 'Phone'));
      expect(_effect<ConfirmChoice>(t).label, 'Phone');
    });
  });

  group('ending', () {
    test('a spoken goodbye answers, then closes', () {
      final bye = _step(listening, SpeechHeard(listening.turnId, 'Bye.'));
      expect(_effect<SpeakLine>(bye).text, _copy.goodbye);
      expect(_step(bye.state, SpeechFinished(bye.state.turnId)).effects, contains(isA<CloseVoiceScreen>()));
    });

    test('a typed goodbye closes at once', () {
      final t = _step(listening, const TextSubmitted('bye'));
      expect(t.state.stage, VoiceSessionStage.ended);
      expect(t.effects, contains(isA<CloseVoiceScreen>()));
    });

    test('going to the background keeps an emergency line, but stops ordinary speech', () {
      final s = asked('chest pain');
      final urgent = _step(s, LocalLineStarted(s.turnId, 'Press the green button.', isMedicine: true)).state;
      expect(_step(urgent, const SessionEnded(appInBackground: true)).effects.whereType<StopSpeaking>(), isEmpty);
      expect(_step(urgent, const SessionEnded()).effects.whereType<StopSpeaking>(), hasLength(1));
      final normal = _step(s, ReplyReady(turnId: s.turnId, sentence: 'Hi.')).state;
      expect(_step(normal, const SessionEnded(appInBackground: true)).effects.whereType<StopSpeaking>(), hasLength(1));
    });

    test("the guide's own first words are not cut when its app opens", () {
      final s = asked('open whatsapp');
      final launching = _step(s, ReplyReady(turnId: s.turnId, sentence: '', hasGuide: true, speakReply: false)).state;
      expect(_step(launching, const SessionEnded(appInBackground: true)).effects.whereType<StopSpeaking>(), isEmpty);
    });
  });

  group('phrases', () {
    test('an unfinished sentence waits for the rest and joins it', () {
      final first = _step(listening, SpeechHeard(listening.turnId, 'I want to'));
      expect(first.state.stage, VoiceSessionStage.listening);
      final t = _step(first.state, SpeechHeard(first.state.turnId, 'call my son'));
      expect(_effect<SubmitQuery>(t).text, 'I want to call my son');
      final quiet = _step(first.state, SilenceHeard(first.state.turnId));
      expect(_effect<SubmitQuery>(quiet).text, 'I want to');
    });

    test('complete requests are never held back', () {
      for (final text in ['turn bluetooth on', 'zoom in', 'log in', 'open gmail', 'கூகுள்', 'ஜிமெயில்', 'और बड़ा']) {
        expect(looksUnfinished(text), isFalse, reason: text);
      }
      for (final text in ['I want to', 'make the letters in the', 'எனக்கு', 'मुझे']) {
        expect(looksUnfinished(text), isTrue, reason: text);
      }
    });

    test('goodbyes in six languages, but not inside a request', () {
      for (final text in ["That's all.", 'போதும்', 'बस', 'ಸಾಕು', 'చాలు', 'മതി', 'Thank you, enough']) {
        expect(isFarewell(text), isTrue, reason: text);
      }
      for (final text in ['stop whatsapp sounds', 'close the app', 'बस का टिकट']) {
        expect(isFarewell(text), isFalse, reason: text);
      }
    });
  });
}
