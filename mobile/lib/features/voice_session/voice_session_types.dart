/// States, events and effects of the voice conversation. Pure Dart: no Flutter, no platform
/// channels, so every transition can be unit-tested.
library;

enum VoiceSessionStage { idle, listening, understanding, speaking, choosing, launching, ended }

class VoiceSessionState {
  const VoiceSessionState({
    this.stage = VoiceSessionStage.idle,
    this.turnId = 0,
    this.promptText = '',
    this.userCaption = '',
    this.choices = const [],
    this.choosingYesNo = false,
    this.isMedicine = false,
    this.isOffline = false,
    this.typedMode = false,
    this.showTypeInput = false,
    this.permissionMissing = false,
    this.transcribing = false,
    this.answerMicOpen = false,
    this.keepListening = true,
    this.silenceStreak = 0,
    this.misunderstoodStreak = 0,
    this.thinkingFillerSpoken = false,
    this.pendingUnfinished,
    this.endAfterSpeech = false,
    this.launchAfterSpeech = false,
    this.openingQuestion,
  });

  final VoiceSessionStage stage;

  /// Grows with every turn. A result that carries an older id is ignored.
  final int turnId;

  /// Saarthi's latest words on screen.
  final String promptText;
  final String userCaption;
  final List<String> choices;
  final bool choosingYesNo;
  final bool isMedicine;
  final bool isOffline;

  /// The user typed: the mic stays closed unless they tap the orb.
  final bool typedMode;
  final bool showTypeInput;
  final bool permissionMissing;

  /// Recording has ended and the words are being worked out.
  final bool transcribing;

  /// While choosing: the user may also say the answer.
  final bool answerMicOpen;
  final bool keepListening;
  final int silenceStreak;
  final int misunderstoodStreak;
  final bool thinkingFillerSpoken;

  /// First half of a sentence that stopped mid-way ("I want to").
  final String? pendingUnfinished;
  final bool endAfterSpeech;
  final bool launchAfterSpeech;

  /// Saarthi opened with this question and has no answer yet: it always listens after it.
  final String? openingQuestion;

  bool get isMicOpen =>
      !transcribing &&
      (stage == VoiceSessionStage.listening || (stage == VoiceSessionStage.choosing && answerMicOpen));

  VoiceSessionState copyWith({
    VoiceSessionStage? stage,
    int? turnId,
    String? promptText,
    String? userCaption,
    List<String>? choices,
    bool? choosingYesNo,
    bool? isMedicine,
    bool? isOffline,
    bool? typedMode,
    bool? showTypeInput,
    bool? permissionMissing,
    bool? transcribing,
    bool? answerMicOpen,
    bool? keepListening,
    int? silenceStreak,
    int? misunderstoodStreak,
    bool? thinkingFillerSpoken,
    String? pendingUnfinished,
    bool clearPendingUnfinished = false,
    bool? endAfterSpeech,
    bool? launchAfterSpeech,
    bool clearOpeningQuestion = false,
  }) =>
      VoiceSessionState(
        stage: stage ?? this.stage,
        turnId: turnId ?? this.turnId,
        promptText: promptText ?? this.promptText,
        userCaption: userCaption ?? this.userCaption,
        choices: choices ?? this.choices,
        choosingYesNo: choosingYesNo ?? this.choosingYesNo,
        isMedicine: isMedicine ?? this.isMedicine,
        isOffline: isOffline ?? this.isOffline,
        typedMode: typedMode ?? this.typedMode,
        showTypeInput: showTypeInput ?? this.showTypeInput,
        permissionMissing: permissionMissing ?? this.permissionMissing,
        transcribing: transcribing ?? this.transcribing,
        answerMicOpen: answerMicOpen ?? this.answerMicOpen,
        keepListening: keepListening ?? this.keepListening,
        silenceStreak: silenceStreak ?? this.silenceStreak,
        misunderstoodStreak: misunderstoodStreak ?? this.misunderstoodStreak,
        thinkingFillerSpoken: thinkingFillerSpoken ?? this.thinkingFillerSpoken,
        pendingUnfinished: clearPendingUnfinished ? null : (pendingUnfinished ?? this.pendingUnfinished),
        endAfterSpeech: endAfterSpeech ?? this.endAfterSpeech,
        launchAfterSpeech: launchAfterSpeech ?? this.launchAfterSpeech,
        openingQuestion: clearOpeningQuestion ? null : openingQuestion,
      );
}

sealed class VoiceSessionEvent {
  const VoiceSessionEvent();
}

class SessionOpened extends VoiceSessionEvent {
  const SessionOpened({
    this.listenImmediately = true,
    this.typedMode = false,
    this.keepListening = true,
    this.question,
  });
  final bool listenImmediately;
  final bool typedMode;
  final bool keepListening;

  /// Asked before the first listening, when the user tapped a shortcut.
  final String? question;
}

class OrbTapped extends VoiceSessionEvent {
  const OrbTapped({this.keepListening});
  final bool? keepListening;
}

class ToggleTypeInput extends VoiceSessionEvent {
  const ToggleTypeInput();
}

/// Words that did not come from this screen's mic: typed, or said during a guide ([fromVoice]).
class TextSubmitted extends VoiceSessionEvent {
  const TextSubmitted(this.text, {this.fromVoice = false});
  final String text;
  final bool fromVoice;
}

/// Recording ended with sound in it; the words are still being worked out.
class SpeechCaptured extends VoiceSessionEvent {
  const SpeechCaptured(this.turnId);
  final int turnId;
}

class SpeechHeard extends VoiceSessionEvent {
  const SpeechHeard(this.turnId, this.text);
  final int turnId;
  final String text;
}

class SilenceHeard extends VoiceSessionEvent {
  const SilenceHeard(this.turnId);
  final int turnId;
}

class NotUnderstood extends VoiceSessionEvent {
  const NotUnderstood(this.turnId);
  final int turnId;
}

class ThinkingSlow extends VoiceSessionEvent {
  const ThinkingSlow(this.turnId);
  final int turnId;
}

/// The phone itself is saying [text] now (medicine and memory answers speak their own lines).
class LocalLineStarted extends VoiceSessionEvent {
  const LocalLineStarted(this.turnId, this.text, {this.isMedicine = false});
  final int turnId;
  final String text;
  final bool isMedicine;
}

class ReplyReady extends VoiceSessionEvent {
  const ReplyReady({
    required this.turnId,
    required this.sentence,
    this.hasGuide = false,
    this.choices = const [],
    this.isYesNo = false,
    this.isMedicine = false,
    this.speakReply = true,
    this.mediaPlaying = false,
  });
  final int turnId;
  final String sentence;
  final bool hasGuide;
  final List<String> choices;
  final bool isYesNo;
  final bool isMedicine;

  /// False when the user typed, or when the phone already said it.
  final bool speakReply;
  final bool mediaPlaying;
}

class SpeechFinished extends VoiceSessionEvent {
  const SpeechFinished(this.turnId, {this.mediaPlaying = false});
  final int turnId;
  final bool mediaPlaying;
}

class ChoiceTapped extends VoiceSessionEvent {
  const ChoiceTapped(this.index, this.label);
  final int index;
  final String label;
}

class GuideLaunchResult extends VoiceSessionEvent {
  const GuideLaunchResult(this.turnId, {required this.started, this.failureSentence = '', this.needsPermission = false});
  final int turnId;
  final bool started;
  final String failureSentence;
  final bool needsPermission;
}

class OfflineDetected extends VoiceSessionEvent {
  const OfflineDetected(this.turnId, {this.promptText = ''});
  final int turnId;
  final String promptText;
}

class SessionEnded extends VoiceSessionEvent {
  const SessionEnded({this.appInBackground = false});

  /// Another app came to the front: a medicine or emergency line must still finish.
  final bool appInBackground;
}

sealed class VoiceSessionEffect {
  const VoiceSessionEffect();
}

class StopSpeaking extends VoiceSessionEffect {
  const StopSpeaking();
}

class StopListening extends VoiceSessionEffect {
  const StopListening();
}

class StartListening extends VoiceSessionEffect {
  const StartListening(this.turnId, {this.delay = Duration.zero});
  final int turnId;
  final Duration delay;
}

class SpeakLine extends VoiceSessionEffect {
  const SpeakLine(this.turnId, this.text, {this.deviceOnly = false});
  final int turnId;
  final String text;
  final bool deviceOnly;
}

class SubmitQuery extends VoiceSessionEffect {
  const SubmitQuery(this.turnId, this.text, {required this.fromVoice});
  final int turnId;
  final String text;
  final bool fromVoice;
}

class ConfirmChoice extends VoiceSessionEffect {
  const ConfirmChoice(this.turnId, {required this.index, required this.label, required this.isYesNo, required this.fromVoice});
  final int turnId;
  final int index;
  final String label;
  final bool isYesNo;
  final bool fromVoice;
}

class LaunchGuide extends VoiceSessionEffect {
  const LaunchGuide(this.turnId);
  final int turnId;
}

class ScheduleThinkingTimer extends VoiceSessionEffect {
  const ScheduleThinkingTimer(this.turnId);
  final int turnId;
}

class CancelTimers extends VoiceSessionEffect {
  const CancelTimers();
}

class CloseVoiceScreen extends VoiceSessionEffect {
  const CloseVoiceScreen();
}

/// The fixed lines Saarthi says on this screen, in one language.
class VoiceSessionCopy {
  const VoiceSessionCopy({
    required this.firstSilence,
    required this.goodbye,
    required this.thinking,
    required this.sayAgain,
    required this.pickOne,
    required this.suggestions,
  });

  final String firstSilence;
  final String goodbye;
  final String thinking;
  final String sayAgain;
  final String pickOne;
  final List<String> suggestions;
}

class VoiceSessionTransition {
  const VoiceSessionTransition(this.state, [this.effects = const []]);
  final VoiceSessionState state;
  final List<VoiceSessionEffect> effects;
}
