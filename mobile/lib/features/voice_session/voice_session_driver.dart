import 'dart:async';

import 'package:flutter/foundation.dart';

import '../../core/app_language.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/settings_store.dart';
import '../confirm/confirm_policy.dart';
import 'voice_session_copy.dart';
import 'voice_session_machine.dart';

/// What Saarthi answers to one request, and what starting it means.
class VoiceReply {
  const VoiceReply({
    required this.sentence,
    this.choices = const [],
    this.isYesNo = false,
    this.isMedicine = false,
    this.alreadySpoken = false,
    this.launch,
    this.launchNeedsPermission = false,
    this.failureSentence,
    this.afterClose,
  });

  final String sentence;
  final List<String> choices;

  /// [choices] are Yes and No; Yes runs [launch].
  final bool isYesNo;
  final bool isMedicine;

  /// The phone said it while answering, so it is only shown.
  final bool alreadySpoken;

  /// Starts the guide, opens the app, or (true at once) just closes the screen.
  final Future<bool> Function()? launch;

  /// When [launch] fails, the reason is a missing permission.
  final bool launchNeedsPermission;

  /// Read when [launch] returned false: what went wrong, or null when a permission is missing.
  final String? Function()? failureSentence;

  /// Runs on the main screen once the voice screen has closed ("show medicines").
  final VoidCallback? afterClose;
}

/// Progress the host reports while it works out a reply.
class VoiceReplyProgress {
  const VoiceReplyProgress({required this.onLocalLine, required this.onBackendStart});

  final void Function(String line, {bool isMedicine}) onLocalLine;

  /// The request left the phone; only now may Saarthi say "One moment".
  final VoidCallback onBackendStart;
}

/// What the conversation needs from the rest of the app.
abstract interface class VoiceSessionHost {
  AppLanguage get language;

  /// The next answer is about medicines and must not go to cloud speech-to-text.
  bool get nextAnswerOnDevice;
  Future<bool> isOnline();
  Future<VoiceHeard?> hear();
  Future<String?> textOf(VoiceHeard heard);
  Future<String?> hearOnDevice();
  Future<VoiceReply> reply(String text, {required bool fromVoice, required VoiceReplyProgress progress});

  /// [guideStarted]: the user may come back with a follow-up, so keep the context.
  void conversationEnded({required bool guideStarted});
}

/// Runs the effects of [VoiceSessionMachine]: mic, voice, requests and guide start.
class VoiceSessionDriver extends ChangeNotifier {
  VoiceSessionDriver(this._host);

  final VoiceSessionHost _host;

  VoiceSessionState _state = const VoiceSessionState();
  VoiceSessionState get state => _state;

  bool _open = false;
  bool get isOpen => _open;

  /// The conversation is over; the screen should close itself.
  bool _closeRequested = false;
  bool get closeRequested => _closeRequested;

  VoiceReply? _pending;
  VoidCallback? _afterClose;
  Timer? _thinkingTimer;
  int _backendTurn = -1;
  int _slowTurn = -1;
  Future<void>? _recording;
  bool _disposed = false;

  /// Makes a full request of a short answer to the opening question; kept until one got a reply.
  String Function(String said)? _shapeAnswer;

  /// Starts a conversation. [listen]: open the mic at once; otherwise wait for [submit].
  /// [question] is asked before listening, and [shapeAnswer] turns its answer into a request.
  void open({
    required bool listen,
    bool typed = false,
    String? question,
    String Function(String said)? shapeAnswer,
  }) {
    _shapeAnswer = shapeAnswer;
    _open = true;
    _closeRequested = false;
    _pending = null;
    _afterClose = null;
    _dispatch(SessionOpened(
      listenImmediately: listen,
      typedMode: typed,
      keepListening: _keepListening,
      question: question,
    ));
  }

  void submit(String text, {required bool fromVoice}) => _dispatch(TextSubmitted(text, fromVoice: fromVoice));

  void tapOrb() => _dispatch(OrbTapped(keepListening: _keepListening));

  void tapChoice(int index, String label) => _dispatch(ChoiceTapped(index, label));

  void toggleTypeInput() => _dispatch(const ToggleTypeInput());

  /// Starts an answer that needs no request (an offline quick guide).
  void startPrepared(VoiceReply reply) {
    _pending = reply;
    _dispatch(ReplyReady(
      turnId: _state.turnId,
      sentence: reply.sentence,
      hasGuide: reply.launch != null && !reply.isYesNo,
      choices: reply.choices,
      isYesNo: reply.isYesNo,
      speakReply: !_state.typedMode,
    ));
  }

  /// The screen closed or the app went to the background. Safe to call more than once.
  void end({bool appInBackground = false}) {
    if (!_open) return;
    final guideStarted = _guideStarted || _state.stage == VoiceSessionStage.launching;
    _open = false;
    _guideStarted = false;
    _dispatch(SessionEnded(appInBackground: appInBackground));
    _host.conversationEnded(guideStarted: guideStarted);
  }

  bool _guideStarted = false;

  /// What to do on the main screen after closing; read once.
  VoidCallback? takeAfterClose() {
    final action = _afterClose;
    _afterClose = null;
    return action;
  }

  @override
  void dispose() {
    end();
    _disposed = true;
    super.dispose();
  }

  bool get _keepListening => SettingsStore.current.value.keepListening;

  void _dispatch(VoiceSessionEvent event) {
    if (_disposed) return;
    final next = VoiceSessionMachine.reduce(_state, event, voiceSessionCopy(_host.language));
    final changed = !identical(next.state, _state);
    _state = next.state;
    if (changed) notifyListeners();
    next.effects.forEach(_run);
  }

  void _run(VoiceSessionEffect effect) {
    switch (effect) {
      case StopSpeaking():
        unawaited(SaarthiBridge.stopSpeaking());
      case StopListening():
        unawaited(SaarthiBridge.stopVoiceInput());
      case StartListening():
        unawaited(_listen(effect));
      case SpeakLine():
        unawaited(_speak(effect));
      case SubmitQuery():
        unawaited(_submitQuery(effect));
      case ConfirmChoice():
        unawaited(_confirmChoice(effect));
      case LaunchGuide():
        unawaited(_launch(effect.turnId));
      case ScheduleThinkingTimer():
        _thinkingTimer?.cancel();
        _thinkingTimer = Timer(VoiceSessionMachine.slowThinkingThreshold, () => _thinkingIsSlow(effect.turnId));
      case CancelTimers():
        _thinkingTimer?.cancel();
        _thinkingTimer = null;
      case CloseVoiceScreen():
        _closeRequested = true;
        if (!_disposed) notifyListeners();
    }
  }

  bool _isCurrent(int turnId) => !_disposed && turnId == _state.turnId && _state.stage != VoiceSessionStage.ended;

  /// "One moment" may only be said while waiting for the network. During a phone-side answer
  /// (an emergency card, a medicine question) it would talk over something important.
  void _thinkingIsSlow(int turnId) {
    _slowTurn = turnId;
    if (_backendTurn == turnId) _dispatch(ThinkingSlow(turnId));
  }

  Future<void> _listen(StartListening effect) async {
    if (effect.delay > Duration.zero) await Future<void>.delayed(effect.delay);
    // One recording at a time: let a stopped one hand back the mic first.
    await _recording?.timeout(const Duration(seconds: 2), onTimeout: () {});
    if (!_isCurrent(effect.turnId)) return;
    final done = Completer<void>();
    _recording = done.future;
    try {
      await (_host.nextAnswerOnDevice ? _recordOnDevice(effect.turnId) : _record(effect.turnId, done));
    } catch (_) {
      _dispatch(NotUnderstood(effect.turnId));
    } finally {
      if (!done.isCompleted) done.complete();
    }
  }

  Future<void> _recordOnDevice(int turnId) async {
    final said = (await _host.hearOnDevice())?.trim() ?? '';
    _dispatch(said.isEmpty ? SilenceHeard(turnId) : SpeechHeard(turnId, said));
  }

  Future<void> _record(int turnId, Completer<void> micFree) async {
    if (!await _host.isOnline()) {
      if (!_isCurrent(turnId)) return;
      _dispatch(OfflineDetected(turnId, promptText: voiceOffline(_host.language)));
      await SaarthiBridge.playOfflineVoicePrompt(_host.language);
      return;
    }
    if (!_isCurrent(turnId)) return;
    final heard = await _host.hear();
    micFree.complete();
    if (heard == null) {
      _dispatch(SilenceHeard(turnId));
      return;
    }
    _dispatch(SpeechCaptured(turnId));
    final text = await _host.textOf(heard);
    _dispatch(text == null ? NotUnderstood(turnId) : SpeechHeard(turnId, text));
  }

  Future<void> _speak(SpeakLine effect) async {
    await SaarthiBridge.speakAndWait(effect.text, _host.language.code, deviceOnly: effect.deviceOnly);
    if (!_isCurrent(effect.turnId)) return;
    final media = await SaarthiBridge.isMediaPlaying();
    _dispatch(SpeechFinished(effect.turnId, mediaPlaying: media));
  }

  Future<void> _submitQuery(SubmitQuery effect) async {
    final waiting = _pending;
    if (waiting != null && waiting.isYesNo) {
      final answer = parseYesNo(effect.text);
      if (answer != YesNo.unclear) {
        _answerYesNo(effect.turnId, answer == YesNo.yes, fromVoice: effect.fromVoice);
        return;
      }
      // "No, in the phone" is a corrected request, not a plain no.
    }
    final request = _shapeAnswer?.call(effect.text) ?? effect.text;
    await _ask(effect.turnId, request, fromVoice: effect.fromVoice);
  }

  Future<void> _confirmChoice(ConfirmChoice effect) async {
    _shapeAnswer = null;
    if (effect.isYesNo && _pending != null) {
      _answerYesNo(effect.turnId, effect.index == 0, fromVoice: effect.fromVoice);
      return;
    }
    await _ask(effect.turnId, effect.label, fromVoice: effect.fromVoice);
  }

  void _answerYesNo(int turnId, bool yes, {required bool fromVoice}) {
    if (yes) {
      _dispatch(ReplyReady(turnId: turnId, sentence: '', hasGuide: true, speakReply: false));
      return;
    }
    _pending = null;
    _dispatch(ReplyReady(turnId: turnId, sentence: voiceWhatInstead(_host.language), speakReply: fromVoice));
  }

  Future<void> _ask(int turnId, String text, {required bool fromVoice}) async {
    _pending = null;
    final VoiceReply reply;
    try {
      reply = await _host.reply(
        text,
        fromVoice: fromVoice,
        progress: VoiceReplyProgress(
          onLocalLine: (line, {bool isMedicine = false}) =>
              _dispatch(LocalLineStarted(turnId, line, isMedicine: isMedicine)),
          onBackendStart: () {
            _backendTurn = turnId;
            if (_slowTurn == turnId) _dispatch(ThinkingSlow(turnId));
          },
        ),
      );
    } catch (_) {
      _dispatch(NotUnderstood(turnId));
      return;
    }
    if (!_isCurrent(turnId)) return;
    _shapeAnswer = null;
    _pending = reply;
    final speak = fromVoice && !reply.alreadySpoken;
    final media = !speak && await SaarthiBridge.isMediaPlaying();
    _dispatch(ReplyReady(
      turnId: turnId,
      sentence: reply.sentence,
      hasGuide: reply.launch != null && !reply.isYesNo,
      choices: reply.choices,
      isYesNo: reply.isYesNo,
      isMedicine: reply.isMedicine,
      speakReply: speak,
      mediaPlaying: media,
    ));
  }

  Future<void> _launch(int turnId) async {
    final reply = _pending;
    _pending = null;
    var started = false;
    try {
      started = await (reply?.launch?.call() ?? Future.value(false));
    } catch (error) {
      debugPrint('Guide launch failed: ${error.runtimeType}');
    }
    if (started) _guideStarted = true;
    if (!_isCurrent(turnId)) return;
    if (started) _afterClose = reply?.afterClose;
    final lang = _host.language;
    final knownFailure = started ? null : reply?.failureSentence?.call();
    final needsPermission = knownFailure == null && (reply?.launchNeedsPermission ?? false);
    _dispatch(GuideLaunchResult(
      turnId,
      started: started,
      needsPermission: needsPermission,
      failureSentence:
          knownFailure ?? (needsPermission ? voiceGuideNeedsPermission(lang) : voiceCouldNotOpen(lang)),
    ));
  }
}
