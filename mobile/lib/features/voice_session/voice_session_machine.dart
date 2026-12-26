/// The rules of the voice conversation: listen, understand, speak, listen again.
/// Pure and immutable; the driver performs the returned effects.
library;

import 'voice_session_phrases.dart';
import 'voice_session_types.dart';

export 'voice_session_types.dart';

class VoiceSessionMachine {
  const VoiceSessionMachine._();

  /// Gap after Saarthi's voice, so the mic does not hear it.
  static const Duration postSpeechMicDelay = Duration(milliseconds: 250);
  static const Duration slowThinkingThreshold = Duration(milliseconds: 1500);
  static const int maxChoices = 3;

  static VoiceSessionTransition reduce(VoiceSessionState s, VoiceSessionEvent event, VoiceSessionCopy copy) =>
      switch (event) {
        SessionOpened() => _opened(s, event),
        OrbTapped() => _orbTapped(s, event),
        ToggleTypeInput() => _toggleType(s),
        TextSubmitted() => _textSubmitted(s, event, copy),
        SpeechCaptured() => _isHearing(s, event.turnId)
            ? VoiceSessionTransition(s.copyWith(transcribing: true))
            : VoiceSessionTransition(s),
        SpeechHeard() => _speechHeard(s, event, copy),
        SilenceHeard() => _silence(s, event.turnId, copy),
        NotUnderstood() => _notUnderstood(s, event, copy),
        ThinkingSlow() => _thinkingSlow(s, event, copy),
        LocalLineStarted() => _localLine(s, event),
        ReplyReady() => _reply(s, event),
        SpeechFinished() => event.turnId == s.turnId && s.stage == VoiceSessionStage.speaking
            ? _afterSpeech(s, mediaPlaying: event.mediaPlaying)
            : VoiceSessionTransition(s),
        ChoiceTapped() => _choiceTapped(s, event),
        GuideLaunchResult() => _launchResult(s, event),
        OfflineDetected() => _offline(s, event),
        SessionEnded() => _ended(s, event),
      };

  static bool _isHearing(VoiceSessionState s, int turnId) =>
      turnId == s.turnId && (s.stage == VoiceSessionStage.listening || s.stage == VoiceSessionStage.choosing);

  static VoiceSessionTransition _opened(VoiceSessionState s, SessionOpened e) {
    final turn = s.turnId + 1;
    final listen = e.listenImmediately && !e.typedMode;
    final question = e.question;
    if (listen && question != null) {
      return _speak(
        VoiceSessionState(
          turnId: turn,
          promptText: question,
          keepListening: e.keepListening,
          openingQuestion: question,
        ),
        question,
      );
    }
    return VoiceSessionTransition(
      VoiceSessionState(
        stage: listen ? VoiceSessionStage.listening : VoiceSessionStage.idle,
        turnId: turn,
        typedMode: e.typedMode,
        keepListening: e.keepListening,
      ),
      [if (listen) StartListening(turn)],
    );
  }

  static VoiceSessionTransition _orbTapped(VoiceSessionState s, OrbTapped e) {
    // "I have finished talking."
    if (s.isMicOpen) return VoiceSessionTransition(s, const [StopListening()]);
    switch (s.stage) {
      case VoiceSessionStage.listening || VoiceSessionStage.understanding || VoiceSessionStage.launching:
        return VoiceSessionTransition(s);
      case VoiceSessionStage.idle ||
            VoiceSessionStage.speaking ||
            VoiceSessionStage.choosing ||
            VoiceSessionStage.ended:
        final turn = s.turnId + 1;
        return VoiceSessionTransition(
          s.copyWith(
            stage: VoiceSessionStage.listening,
            turnId: turn,
            typedMode: false,
            isOffline: false,
            permissionMissing: false,
            transcribing: false,
            silenceStreak: 0,
            endAfterSpeech: false,
            launchAfterSpeech: false,
            keepListening: e.keepListening,
          ),
          [const CancelTimers(), const StopSpeaking(), StartListening(turn)],
        );
    }
  }

  static VoiceSessionTransition _toggleType(VoiceSessionState s) {
    final show = !s.showTypeInput;
    if (!show || !(s.isMicOpen || s.transcribing)) {
      return VoiceSessionTransition(s.copyWith(showTypeInput: show, typedMode: show ? true : null));
    }
    return VoiceSessionTransition(
      s.copyWith(
        showTypeInput: true,
        typedMode: true,
        transcribing: false,
        answerMicOpen: false,
        turnId: s.turnId + 1,
        stage: s.choices.isEmpty ? VoiceSessionStage.idle : VoiceSessionStage.choosing,
      ),
      const [StopListening()],
    );
  }

  static VoiceSessionTransition _textSubmitted(VoiceSessionState s, TextSubmitted e, VoiceSessionCopy copy) {
    final text = e.text.trim();
    if (text.isEmpty) return VoiceSessionTransition(s);
    if (isFarewell(text)) return _goodbye(s, text, copy, speak: e.fromVoice);
    return _understand(s.copyWith(typedMode: !e.fromVoice), text, fromVoice: e.fromVoice, interrupt: true);
  }

  static VoiceSessionTransition _speechHeard(VoiceSessionState s, SpeechHeard e, VoiceSessionCopy copy) {
    if (!_isHearing(s, e.turnId)) return VoiceSessionTransition(s);
    final text = e.text.trim();
    if (text.isEmpty) return _silence(s, e.turnId, copy);
    if (isFarewell(text)) return _goodbye(s, text, copy, speak: true);
    final firstHalf = s.pendingUnfinished;
    if (firstHalf == null && s.choices.isEmpty && looksUnfinished(text)) {
      final turn = s.turnId + 1;
      return VoiceSessionTransition(
        s.copyWith(turnId: turn, userCaption: text, pendingUnfinished: text, transcribing: false, silenceStreak: 0),
        [StartListening(turn)],
      );
    }
    return _understand(s, firstHalf == null ? text : '$firstHalf $text', fromVoice: true);
  }

  static VoiceSessionTransition _understand(
    VoiceSessionState s,
    String text, {
    required bool fromVoice,
    bool interrupt = false,
  }) {
    final turn = s.turnId + 1;
    return VoiceSessionTransition(
      s.copyWith(
        stage: VoiceSessionStage.understanding,
        turnId: turn,
        userCaption: text,
        choices: const [],
        choosingYesNo: false,
        isMedicine: false,
        isOffline: false,
        permissionMissing: false,
        transcribing: false,
        silenceStreak: 0,
        thinkingFillerSpoken: false,
        clearPendingUnfinished: true,
        clearOpeningQuestion: true,
        endAfterSpeech: false,
        launchAfterSpeech: false,
      ),
      [
        const CancelTimers(),
        if (interrupt) ...const [StopListening(), StopSpeaking()],
        ScheduleThinkingTimer(turn),
        SubmitQuery(turn, text, fromVoice: fromVoice),
      ],
    );
  }

  static VoiceSessionTransition _goodbye(VoiceSessionState s, String said, VoiceSessionCopy copy, {required bool speak}) {
    final next = s.copyWith(
      turnId: s.turnId + 1,
      userCaption: said,
      promptText: copy.goodbye,
      choices: const [],
      choosingYesNo: false,
      transcribing: false,
      clearPendingUnfinished: true,
    );
    if (!speak) {
      return VoiceSessionTransition(
        next.copyWith(stage: VoiceSessionStage.ended),
        const [CancelTimers(), StopListening(), StopSpeaking(), CloseVoiceScreen()],
      );
    }
    return _speak(next.copyWith(endAfterSpeech: true, launchAfterSpeech: false), copy.goodbye);
  }

  /// Speaks [line] in the turn already set on [s].
  static VoiceSessionTransition _speak(VoiceSessionState s, String line, {bool deviceOnly = false}) =>
      VoiceSessionTransition(
        s.copyWith(stage: VoiceSessionStage.speaking, transcribing: false),
        [const CancelTimers(), SpeakLine(s.turnId, line, deviceOnly: deviceOnly)],
      );

  static VoiceSessionTransition _silence(VoiceSessionState s, int turnId, VoiceSessionCopy copy) {
    if (!_isHearing(s, turnId)) return VoiceSessionTransition(s);
    final firstHalf = s.pendingUnfinished;
    if (firstHalf != null) return _understand(s, firstHalf, fromVoice: true);
    final question = s.openingQuestion;
    if (s.silenceStreak == 0 && (s.keepListening || question != null)) {
      // A question, or buttons on screen: ask the same again; otherwise the general line.
      final line = question ?? (s.choices.isEmpty || s.promptText.isEmpty ? copy.firstSilence : s.promptText);
      return _speak(s.copyWith(turnId: s.turnId + 1, promptText: line, silenceStreak: 1), line, deviceOnly: s.isMedicine);
    }
    // Quiet again: stop without a word. The orb shows "Tap to talk"; any buttons still work.
    return VoiceSessionTransition(
      s.copyWith(stage: VoiceSessionStage.ended, turnId: s.turnId + 1, transcribing: false, silenceStreak: 0),
      const [CancelTimers(), StopListening()],
    );
  }

  static VoiceSessionTransition _notUnderstood(VoiceSessionState s, NotUnderstood e, VoiceSessionCopy copy) {
    final waiting = _isHearing(s, e.turnId) || (e.turnId == s.turnId && s.stage == VoiceSessionStage.understanding);
    if (!waiting) return VoiceSessionTransition(s);
    final streak = s.misunderstoodStreak + 1;
    final offerSuggestions = streak >= 2 && s.choices.isEmpty;
    final line = offerSuggestions ? copy.pickOne : copy.sayAgain;
    final next = s.copyWith(
      turnId: s.turnId + 1,
      promptText: line,
      misunderstoodStreak: streak,
      choices: offerSuggestions ? copy.suggestions.take(maxChoices).toList(growable: false) : null,
      choosingYesNo: offerSuggestions ? false : null,
    );
    return s.typedMode ? _afterSpeech(next, mediaPlaying: false) : _speak(next, line);
  }

  static VoiceSessionTransition _thinkingSlow(VoiceSessionState s, ThinkingSlow e, VoiceSessionCopy copy) {
    if (e.turnId != s.turnId ||
        s.stage != VoiceSessionStage.understanding ||
        s.thinkingFillerSpoken ||
        s.typedMode) {
      return VoiceSessionTransition(s);
    }
    return VoiceSessionTransition(
      s.copyWith(thinkingFillerSpoken: true, promptText: copy.thinking),
      [SpeakLine(s.turnId, copy.thinking)],
    );
  }

  static VoiceSessionTransition _localLine(VoiceSessionState s, LocalLineStarted e) {
    if (e.turnId != s.turnId || s.stage == VoiceSessionStage.ended) return VoiceSessionTransition(s);
    return VoiceSessionTransition(
      s.copyWith(stage: VoiceSessionStage.speaking, promptText: e.text, isMedicine: e.isMedicine),
      const [CancelTimers()],
    );
  }

  static VoiceSessionTransition _reply(VoiceSessionState s, ReplyReady e) {
    if (e.turnId != s.turnId || s.stage == VoiceSessionStage.ended) return VoiceSessionTransition(s);
    final full = e.sentence.trim();
    // Answers and warnings are shown and spoken whole. Only a guide start is cut to one calm line.
    final line = e.hasGuide && !e.isMedicine ? firstSentence(full) : full;
    final next = s.copyWith(
      turnId: s.turnId + 1,
      promptText: line.isEmpty ? null : line,
      choices: e.choices.take(maxChoices).toList(growable: false),
      choosingYesNo: e.isYesNo,
      isMedicine: e.isMedicine,
      isOffline: false,
      transcribing: false,
      misunderstoodStreak: 0,
      silenceStreak: 0,
      launchAfterSpeech: e.hasGuide,
      endAfterSpeech: false,
    );
    if (e.speakReply && line.isNotEmpty) return _speak(next, line, deviceOnly: e.isMedicine);
    final settled = _afterSpeech(next, mediaPlaying: e.mediaPlaying);
    return VoiceSessionTransition(settled.state, [const CancelTimers(), ...settled.effects]);
  }

  /// Where the conversation goes once Saarthi has finished talking.
  static VoiceSessionTransition _afterSpeech(VoiceSessionState s, {required bool mediaPlaying}) {
    if (s.endAfterSpeech) {
      return VoiceSessionTransition(
        s.copyWith(stage: VoiceSessionStage.ended, endAfterSpeech: false),
        const [CancelTimers(), CloseVoiceScreen()],
      );
    }
    final turn = s.turnId + 1;
    if (s.launchAfterSpeech) {
      return VoiceSessionTransition(
        s.copyWith(stage: VoiceSessionStage.launching, turnId: turn, launchAfterSpeech: false),
        [LaunchGuide(turn)],
      );
    }
    final mayListen = s.openingQuestion != null || (s.keepListening && !mediaPlaying);
    final reopenMic = mayListen && !s.typedMode && !s.permissionMissing;
    final stage = s.choices.isNotEmpty
        ? VoiceSessionStage.choosing
        : (reopenMic ? VoiceSessionStage.listening : VoiceSessionStage.idle);
    return VoiceSessionTransition(
      s.copyWith(stage: stage, turnId: turn, answerMicOpen: reopenMic),
      [if (reopenMic) StartListening(turn, delay: postSpeechMicDelay)],
    );
  }

  static VoiceSessionTransition _choiceTapped(VoiceSessionState s, ChoiceTapped e) {
    if (s.choices.isEmpty || s.stage == VoiceSessionStage.understanding || s.stage == VoiceSessionStage.launching) {
      return VoiceSessionTransition(s);
    }
    final turn = s.turnId + 1;
    return VoiceSessionTransition(
      s.copyWith(
        stage: VoiceSessionStage.understanding,
        turnId: turn,
        userCaption: e.label,
        clearOpeningQuestion: true,
        choices: const [],
        choosingYesNo: false,
        transcribing: false,
        silenceStreak: 0,
        thinkingFillerSpoken: false,
      ),
      [
        const CancelTimers(),
        const StopListening(),
        const StopSpeaking(),
        ScheduleThinkingTimer(turn),
        ConfirmChoice(turn, index: e.index, label: e.label, isYesNo: s.choosingYesNo, fromVoice: !s.typedMode),
      ],
    );
  }

  static VoiceSessionTransition _launchResult(VoiceSessionState s, GuideLaunchResult e) {
    if (e.turnId != s.turnId || s.stage != VoiceSessionStage.launching) return VoiceSessionTransition(s);
    if (e.started) {
      return VoiceSessionTransition(
        s.copyWith(stage: VoiceSessionStage.ended),
        const [CancelTimers(), CloseVoiceScreen()],
      );
    }
    final next = s.copyWith(
      turnId: s.turnId + 1,
      promptText: e.failureSentence,
      permissionMissing: e.needsPermission,
    );
    return s.typedMode ? _afterSpeech(next, mediaPlaying: false) : _speak(next, e.failureSentence);
  }

  static VoiceSessionTransition _offline(VoiceSessionState s, OfflineDetected e) {
    if (e.turnId != s.turnId || s.stage == VoiceSessionStage.ended) return VoiceSessionTransition(s);
    return VoiceSessionTransition(
      s.copyWith(
        stage: VoiceSessionStage.idle,
        turnId: s.turnId + 1,
        isOffline: true,
        promptText: e.promptText,
        choices: const [],
        transcribing: false,
        clearPendingUnfinished: true,
      ),
      const [CancelTimers(), StopListening()],
    );
  }

  static VoiceSessionTransition _ended(VoiceSessionState s, SessionEnded e) {
    if (s.stage == VoiceSessionStage.ended) return VoiceSessionTransition(s);
    // While launching, the guide's own voice is starting. In the background, a medicine or
    // emergency line ("press the green button") must be heard to the end.
    final keepVoice = s.stage == VoiceSessionStage.launching || (e.appInBackground && s.isMedicine);
    return VoiceSessionTransition(
      s.copyWith(
        stage: VoiceSessionStage.ended,
        turnId: s.turnId + 1,
        choices: const [],
        choosingYesNo: false,
        transcribing: false,
        endAfterSpeech: false,
        launchAfterSpeech: false,
        clearPendingUnfinished: true,
      ),
      [const CancelTimers(), const StopListening(), if (!keepVoice) const StopSpeaking()],
    );
  }
}
