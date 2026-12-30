import 'dart:async';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../companion/family/sharing_control.dart';
import '../../companion/lesson_again.dart';
import '../../companion/med/med_intercept.dart';
import '../../companion/med/med_live.dart';
import '../../companion/memory/memory_intercept.dart';
import '../../companion/memory/memory_live.dart';
import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/cloud_vision_consent.dart';
import '../../core/conversation_language.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/settings_store.dart';
import '../../core/speech_to_text.dart';
import '../../core/starter_curriculum.dart';
import '../confirm/confirm_policy.dart';
import '../voice_session/voice_session_copy.dart';
import '../voice_session/voice_session_driver.dart';
import 'request_kind.dart';
import 'voice_screen_router.dart';

const String kLastTaskPrefKey = 'saarthi_last_task_prompt';

/// Decides what one request means: an answer from the phone, a Saarthi screen, or a guide from
/// the backend. The turn-taking itself lives in [voice].
class ConversationController implements VoiceSessionHost {
  ConversationController({
    SaarthiBackendApi? backendApi,
    this.connectivityChecker,
    this.confirmPolicy = const ConfirmPolicy(),
    this.memoryIntercept = true,
    this.medIntercept = true,
    this.speechToText,
  }) : api = backendApi ?? SaarthiBackendApi.shared;

  static final ConversationController shared = ConversationController();

  /// Same limit as native ControlGrammar: longer utterances are never control commands.
  static const int _maxCommandWords = 4;

  final SaarthiBackendApi api;
  final Future<bool> Function()? connectivityChecker;
  final ConfirmPolicy confirmPolicy;
  final bool memoryIntercept;
  final bool medIntercept;
  final SpeechToText? speechToText;

  late final VoiceSessionDriver voice = VoiceSessionDriver(this);

  SpeechToText get _stt => speechToText ?? SpeechToText.shared;

  /// The lesson of the next request, and of the request being worked on.
  ({String? id, String? title})? _nextTask;
  ({String? id, String? title})? _activeTask;
  String? _lastUtterance;

  /// The request being worked on, in the user's own words, with any answers they added.
  String? _userRequest;

  /// The last reply was a question about [_userRequest], so the next utterance answers it.
  bool _askedBack = false;
  String? _question;
  List<String> _offered = const [];

  /// The medicine answer asked a question ("which one?"): the next utterance goes to the phone.
  bool _medFollowUp = false;

  BuildContext? Function()? _contextProvider;
  void Function(VoiceScreenTarget)? _onOpenScreen;

  void attachHost({
    BuildContext? Function()? contextProvider,
    void Function(VoiceScreenTarget)? onOpenScreen,
  }) {
    _contextProvider = contextProvider;
    _onOpenScreen = onOpenScreen;
  }

  void detachHost(BuildContext? Function()? contextProvider) {
    if (_contextProvider == contextProvider) {
      _contextProvider = null;
      _onOpenScreen = null;
    }
  }

  /// Clears the conversation (used between tests when sharing [ConversationController.shared]).
  void reset() {
    voice.end();
    _nextTask = null;
    _activeTask = null;
    _lastUtterance = null;
    _userRequest = null;
    _forgetQuestion();
    _medFollowUp = false;
  }

  void dispose() => voice.dispose();

  void _forgetQuestion() {
    _askedBack = false;
    _question = null;
    _offered = const [];
  }

  void prewarm() {
    unawaited(api.prewarmSession(conversationLanguage.value));
  }

  void onAppResumed() {
    unawaited(api.onAppResumed(conversationLanguage.value));
  }

  /// The lesson the next request belongs to (a family lesson, a curriculum card). Only that
  /// request: whatever is said after it is not part of the lesson.
  void setTask({CurriculumTask? task, String? taskId, String? taskTitle}) {
    _nextTask = (id: task?.id ?? taskId, title: task?.titleFor(conversationLanguage.value) ?? taskTitle);
  }

  @override
  AppLanguage get language => conversationLanguage.value;

  @override
  bool get nextAnswerOnDevice => _medFollowUp;

  @override
  Future<bool> isOnline() => connectivityChecker?.call() ?? SaarthiBridge.isOnline();

  @override
  Future<VoiceHeard?> hear() async {
    await api.prepareVoice(language).timeout(const Duration(seconds: 2), onTimeout: () {});
    return _stt.listen(language);
  }

  @override
  Future<String?> textOf(VoiceHeard heard) => _stt.textOf(heard, language);

  @override
  Future<String?> hearOnDevice() async => (await SaarthiBridge.recognizeOnDevice(language.code)).text;

  @override
  void conversationEnded({required bool guideStarted}) {
    _medFollowUp = false;
    _forgetQuestion();
    if (!guideStarted) api.clearConversationContext();
  }

  @override
  Future<VoiceReply> reply(
    String text, {
    required bool fromVoice,
    required VoiceReplyProgress progress,
  }) async {
    var request = text.trim();
    _activeTask = _nextTask;
    _nextTask = null;
    final local = await _medicineReply(request, progress) ?? await _phoneReply(request, progress);
    if (local != null) return local;

    final memory = await _memoryReply(request, progress);
    if (memory.reply != null) return memory.reply!;
    request = memory.rewrite ?? request;

    final target = matchVoiceScreenTarget(request);
    if (target != null) {
      return VoiceReply(
        sentence: _openingLine(target, appLanguage.value),
        launch: () async => true,
        afterClose: () => _onOpenScreen?.call(target),
      );
    }

    if (LessonAgain.matches(request)) {
      final task = LessonAgain.lastVerified(await SaarthiBridge.getTaskOutcomes());
      if (task != null) {
        _activeTask = (id: task.id, title: task.titleFor(language));
        request = task.promptFor(language);
      }
    }
    return _backendReply(request, progress);
  }

  Future<VoiceReply?> _medicineReply(String text, VoiceReplyProgress progress) async {
    final ctx = _contextProvider?.call();
    final medFollowUp = _medFollowUp;
    _medFollowUp = false;
    if (!medIntercept || ctx == null || !ctx.mounted) return null;
    if (!medFollowUp && !MedIntercept.mightHandle(text)) return null;
    final med = await liveMedIntercept(ctx, show: (line) => progress.onLocalLine(line, isMedicine: true))
        .handle(text, language.code);
    if (!med.handled) return null;
    _medFollowUp = med.expectsAnswer;
    return VoiceReply(
      sentence: med.replies.isEmpty ? '' : med.replies.last,
      isMedicine: true,
      alreadySpoken: true,
    );
  }

  /// A control word for the running guide ("repeat", "stop"), or "stop sharing with family".
  Future<VoiceReply?> _phoneReply(String text, VoiceReplyProgress progress) async {
    if (text.split(RegExp(r'\s+')).length <= _maxCommandWords && await SaarthiBridge.handleVoiceCommand(text)) {
      return VoiceReply(sentence: '', alreadySpoken: true, launch: () async => true);
    }
    final ctx = _contextProvider?.call();
    if (ctx == null || !ctx.mounted || !SharingControl.isStopSharingRequest(text)) return null;
    final purged = await liveSharingControl(ctx).stopSharing(source: 'voice');
    return VoiceReply(sentence: _stopSharingReply(language, purged != null));
  }

  Future<({VoiceReply? reply, String? rewrite})> _memoryReply(String text, VoiceReplyProgress progress) async {
    const pass = (reply: null, rewrite: null);
    final ctx = _contextProvider?.call();
    if (!memoryIntercept || ctx == null || !ctx.mounted || !MemoryIntercept.mightHandle(text)) return pass;
    var lastLine = '';
    final outcome = await liveMemoryIntercept(ctx, show: (line) {
      lastLine = line;
      progress.onLocalLine(line);
    }).handle(text);
    if (!outcome.handled) return pass;
    if (outcome.rewrite != null) return (reply: null, rewrite: outcome.rewrite);
    return (reply: VoiceReply(sentence: lastLine, alreadySpoken: true), rewrite: null);
  }

  String _stopSharingReply(AppLanguage lang, bool stopped) => stopped
      ? pickLang(lang,
          en: 'Sharing with family is off.',
          ta: 'குடும்பப் பகிர்வு நிறுத்தப்பட்டது.',
          hi: 'परिवार के साथ साझा करना बंद है।',
          kn: 'ಕುಟುಂಬದೊಂದಿಗೆ ಹಂಚಿಕೆ ನಿಲ್ಲಿಸಲಾಗಿದೆ.',
          te: 'కుటుంబంతో పంచుకోవడం ఆపివేయబడింది.',
          ml: 'കുടുംബവുമായുള്ള പങ്കിടൽ ഓഫാണ്.')
      : pickLang(lang,
          en: 'Okay, sharing stays on.',
          ta: 'சரி, பகிர்வு தொடரும்.',
          hi: 'ठीक है, साझा करना चालू रहेगा।',
          kn: 'ಸರಿ, ಹಂಚಿಕೆ ಮುಂದುವರಿಯುತ್ತದೆ.',
          te: 'సరే, పంచుకోవడం కొనసాగుతుంది.',
          ml: 'ശരി, പങ്കിടൽ തുടരും.');

  String _openingLine(VoiceScreenTarget target, AppLanguage uiLang) {
    return switch (target) {
      VoiceScreenTarget.medicines => pickLang(uiLang,
          en: 'Opening Medicines.',
          ta: 'மருந்துகளைத் திறக்கிறேன்.',
          hi: 'दवाइयाँ खोल रहा हूँ।',
          kn: 'ಔಷಧಿಗಳನ್ನು ತೆರೆಯುತ್ತಿದ್ದೇನೆ.',
          te: 'మందులు తెరుస్తున్నాను.',
          ml: 'മരുന്നുകൾ തുറക്കുന്നു.'),
      VoiceScreenTarget.family => pickLang(uiLang,
          en: 'Opening Connect family.',
          ta: 'குடும்ப இணைப்பைத் திறக்கிறேன்.',
          hi: 'परिवार जोड़ने की स्क्रीन खोल रहा हूँ।',
          kn: 'ಕುಟುಂಬ ಜೋಡಣೆ ತೆರೆಯುತ್ತಿದ್ದೇನೆ.',
          te: 'కుటుంబ జత స్క్రీన్ తెరుస్తున్నాను.',
          ml: 'കുടുംബത്തെ ബന്ധിപ്പിക്കൽ തുറക്കുന്നു.'),
      VoiceScreenTarget.settings => pickLang(uiLang,
          en: 'Opening Settings.',
          ta: 'அமைப்புகளைத் திறக்கிறேன்.',
          hi: 'सेटिंग्स खोल रहा हूँ।',
          kn: 'ಸೆಟ್ಟಿಂಗ್ಸ್ ತೆರೆಯುತ್ತಿದ್ದೇನೆ.',
          te: 'సెట్టింగ్స్ తెరుస్తున్నాను.',
          ml: 'സെറ്റിംഗ്സ് തുറക്കുന്നു.'),
    };
  }

  Future<VoiceReply> _backendReply(String text, VoiceReplyProgress progress) async {
    progress.onBackendStart();
    await SaarthiBridge.stopActiveGuidance();
    if (ActionMode.available.value) await SaarthiBridge.actionStop(silent: true);
    _lastUtterance = text;
    final task = RequestKind.withoutGreeting(text);
    final onPhone = (ActionMode.active || ActionMode.guideLoop) && await SaarthiBridge.knowsTask(task, language.code);
    final answersOldGuide = _askedBack && !onPhone && !RequestKind.startsNew(text, _offered);
    _userRequest = answersOldGuide && _userRequest != null ? '$_userRequest ($text)' : text;
    final asked = answersOldGuide ? _question : null;
    _forgetQuestion();
    if (onPhone) return ActionMode.active ? _actionReply(task) : _guideReply(task);
    // Saarthi never presses a call button, so a WhatsApp call is always shown, not done.
    if (ActionMode.active && !_whatsAppCall.hasMatch(text)) return _actionReply(task);
    if (ActionMode.guideLoop && !answersOldGuide && !_whatsAppCall.hasMatch(text) && !RequestKind.justAsks(text)) {
      return _guideReply(task);
    }
    final plan = await api.sendUtterance(text, language);
    // The same question a second time did not understand the answer: what comes next is new again.
    if (plan.steps.isEmpty && plan.chips.isNotEmpty && plan.replyText != asked) {
      _askedBack = true;
      _question = plan.replyText;
      _offered = plan.chips;
    }
    // "What will the weather be tomorrow?" has no answer in words: a page is to be shown. Then the
    // same guide does it as for every other request, not the old one.
    final shows = plan.steps.isNotEmpty || plan.launchTargetOnStart;
    if (shows && ActionMode.guideLoop && !answersOldGuide && !_whatsAppCall.hasMatch(text)) return _guideReply(task);
    return _replyForPlan(plan, text);
  }

  static final RegExp _whatsAppCall = RegExp(
    r'\bvideo\s*call\b|\bcall\b.*\b(video|whats\s?app)\b|\bwhats\s?app\s+(voice\s+)?call\b',
    caseSensitive: false,
  );

  /// "Do it for me" (action build, consent given, mode chosen): the phone does the task itself, so
  /// the guide planner is not asked first. If the run cannot start, Saarthi guides instead. With no
  /// connection it does neither: the offline guide only opens the app and then calls the task done.
  VoiceReply _actionReply(String goal) => VoiceReply(
        sentence: ActionModeDisclosure.starting(language),
        launch: () async {
          if (await SaarthiBridge.startLocalAction(goal, language.code, guide: false)) return true;
          await api.renewSession(language);
          return _hasServer && (await _startAction(goal) || await _guideInstead(goal));
        },
        launchNeedsPermission: true,
        failureSentence: () => _hasServer ? null : voiceNothingDoneOffline(language),
      );

  /// Guide mode on the action loop. If it cannot start, or no server was ever reached, the old guide does it.
  VoiceReply _guideReply(String goal) => VoiceReply(
        sentence: ActionModeDisclosure.startingGuide(language),
        launch: () async {
          if (await SaarthiBridge.startLocalAction(goal, language.code, guide: true)) return true;
          await api.renewSession(language);
          if (_hasServer && await ActionMode.startGuide(goal, language.code, api.activeBase, api.deviceJwt)) return true;
          return _guideInstead(goal);
        },
        launchNeedsPermission: true,
      );

  bool get _hasServer => api.activeBase != null && api.deviceJwt != null;

  Future<bool> _startAction(String goal) async {
    return ActionMode.start(
      goal,
      language.code,
      api.activeBase,
      api.deviceJwt,
      CloudVisionConsentStore.current.value.granted && SettingsStore.current.value.smartSight,
    );
  }

  Future<bool> _guideInstead(String text) async {
    final plan = await api.sendUtterance(text, language);
    if (plan.steps.isNotEmpty || plan.launchTargetOnStart) return startFloatingGuidance(plan);
    return false;
  }

  /// One of the quick guides that work without internet.
  VoiceReply offlineReply(String prompt) {
    _activeTask = null;
    _lastUtterance = prompt;
    _userRequest = prompt;
    _forgetQuestion();
    return _replyForPlan(api.offlinePlanFor(prompt, language), prompt);
  }

  VoiceReply _replyForPlan(GuidancePlan plan, String text) {
    final package = plan.appPackage;
    if (plan.steps.isEmpty) {
      final opensApp = package != null && plan.launchTargetOnStart;
      return VoiceReply(
        sentence: plan.replyText,
        choices: opensApp ? const [] : plan.chips,
        launch: opensApp ? () => SaarthiBridge.launchPackage(package) : null,
      );
    }
    final policy = SettingsStore.current.value.alwaysConfirm && !confirmPolicy.alwaysConfirm
        ? ConfirmPolicy(minConfidence: confirmPolicy.minConfidence, alwaysConfirm: true)
        : confirmPolicy;
    if (!policy.decide(plan, utterance: text).confirm) {
      return VoiceReply(
        sentence: plan.replyText,
        launch: () => startFloatingGuidance(plan),
        launchNeedsPermission: true,
      );
    }
    final said = plan.replyText.trim();
    return VoiceReply(
      sentence: said.endsWith('?') ? said : '$said ${voiceShallIGuide(language)}'.trim(),
      choices: [voiceYes(language), voiceNo(language)],
      isYesNo: true,
      launch: () => startFloatingGuidance(plan),
      launchNeedsPermission: true,
    );
  }

  Future<bool> startFloatingGuidance(GuidancePlan plan) async {
    final label = _taskLabelFor(plan);
    final taskId = _activeTask?.id;
    final started = await SaarthiBridge.startGuidance(
      steps: plan.steps.map((s) => s.toMap()).toList(),
      language: conversationLanguage.value,
      userRequest: _userRequest ?? '',
      completionText: plan.completionText,
      packageName: plan.appPackage,
      settingsAction: plan.settingsAction,
      launchTargetOnStart: plan.launchTargetOnStart,
      liveAgentMode: plan.isLiveAgent,
      backendUrl: api.activeBase,
      sessionId: api.sessionId,
      deviceJwt: api.deviceJwt,
      eventSeq: api.eventSeq,
      goalPost: plan.goalPost,
      appVersionRange: plan.appVersionRange,
      taskLabel: label,
      taskId: taskId,
    );
    if (started && label != null && label.isNotEmpty) {
      unawaited(
        SharedPreferences.getInstance().then((p) => p.setString(kLastTaskPrefKey, label)).catchError((_) => false),
      );
    }
    return started;
  }

  /// Task title for History and Continue chip: curriculum title -> plan goal -> user prompt -> first step.
  String? _taskLabelFor(GuidancePlan plan) {
    final candidates = [
      _activeTask?.title,
      plan.goal,
      _lastUtterance,
      plan.steps.isNotEmpty ? plan.steps.first.caption : null,
    ];
    for (final c in candidates) {
      final t = c?.trim();
      if (t != null && t.isNotEmpty) return t.length > 80 ? t.substring(0, 80) : t;
    }
    return null;
  }
}
