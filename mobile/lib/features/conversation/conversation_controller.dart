import 'dart:async';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../companion/family/sharing_control.dart';
import '../../companion/lesson_again.dart';
import '../../companion/med/med_intercept.dart';
import '../../companion/med/med_live.dart';
import '../../companion/memory/memory_intercept.dart';
import '../../companion/memory/memory_live.dart';
import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/conversation_language.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/settings_store.dart';
import '../../core/speech_to_text.dart';
import '../../core/starter_curriculum.dart';
import '../confirm/confirm_policy.dart';
import 'conversation_state.dart';
import 'voice_screen_router.dart';

const String kLastTaskPrefKey = 'saarthi_last_task_prompt';

/// Owns the active conversation state, voice capture, local intercepts, and guidance start.
/// Persists across screen navigation when used via [ConversationController.shared].
class ConversationController extends ChangeNotifier {
  ConversationController({
    SaarthiBackendApi? backendApi,
    this.connectivityChecker,
    this.confirmPolicy = const ConfirmPolicy(),
    this.memoryIntercept = true,
    this.medIntercept = true,
    this.listenForConfirmOverride,
  }) : api = backendApi ?? SaarthiBackendApi.shared;

  static final ConversationController shared = ConversationController();

  /// Same limit as native ControlGrammar: longer utterances are never control commands.
  static const int _maxCommandWords = 4;

  final SaarthiBackendApi api;
  final Future<bool> Function()? connectivityChecker;
  final ConfirmPolicy confirmPolicy;
  final bool memoryIntercept;
  final bool medIntercept;
  final Future<String?> Function()? listenForConfirmOverride;

  ConversationState _state = const ConversationState();
  ConversationState get state => _state;

  String? _activeTaskId;
  String? _activeTaskTitle;
  String? _lastUtterance;
  bool _disposed = false;

  BuildContext? Function()? _contextProvider;
  void Function(VoiceScreenTarget)? _onOpenScreen;
  VoidCallback? _onGuidanceStarted;

  void attachHost({
    BuildContext? Function()? contextProvider,
    void Function(VoiceScreenTarget)? onOpenScreen,
    VoidCallback? onGuidanceStarted,
  }) {
    _contextProvider = contextProvider;
    _onOpenScreen = onOpenScreen;
    _onGuidanceStarted = onGuidanceStarted;
  }

  void detachHost(BuildContext? Function()? contextProvider) {
    if (_contextProvider == contextProvider) {
      _contextProvider = null;
      _onOpenScreen = null;
      _onGuidanceStarted = null;
    }
  }

  /// Clears conversation state (used between tests when sharing [ConversationController.shared]).
  void reset() {
    _state = const ConversationState();
    _activeTaskId = null;
    _activeTaskTitle = null;
    _lastUtterance = null;
    _notify();
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  void _setState(ConversationState next) {
    _state = next;
    _notify();
  }

  void _notify() {
    if (!_disposed) notifyListeners();
  }

  void prewarm() {
    unawaited(api.prewarmSession(conversationLanguage.value));
  }

  void onAppResumed() {
    unawaited(api.onAppResumed(conversationLanguage.value));
  }

  Future<void> startVoiceOrOffline() async {
    final online = await (connectivityChecker?.call() ?? SaarthiBridge.isOnline());
    if (_disposed) return;
    if (!online) {
      _setState(_state.copyWith(listening: false, isOffline: true));
      await SaarthiBridge.playOfflineVoicePrompt(conversationLanguage.value);
      return;
    }
    _setState(_state.copyWith(isOffline: false, listening: true, voiceMode: true));
    await _listenOnce();
  }

  void stopListening() {
    SaarthiBridge.stopVoiceInput();
  }

  void cancelListening() {
    _setState(_state.copyWith(listening: false, voiceMode: false));
    SaarthiBridge.stopVoiceInput();
  }

  Future<void> _listenOnce() async {
    final lang = conversationLanguage.value;
    final heard = await _hear(lang);
    if (_disposed || !_state.listening) return;
    if (heard == null) {
      _setState(_state.copyWith(listening: false, voiceMode: false));
      return;
    }
    _setState(_state.copyWith(transcribing: true));
    final text = await _textOf(heard, lang);
    if (_disposed) return;
    _setState(_state.copyWith(transcribing: false, listening: false));
    if (text == null) {
      await _handleUnheardSpeech(lang);
      return;
    }
    await sendMessage(text, fromVoice: true);
  }

  Future<void> _handleUnheardSpeech(AppLanguage lang) async {
    final msg = pickLang(
      lang,
      en: "Sorry, I couldn't hear that. Please tap the mic and try again.",
      ta: 'மன்னிக்கவும், கேட்கவில்லை. மைக்கை தட்டி மீண்டும் சொல்லுங்கள்.',
      hi: 'माफ़ कीजिए, सुनाई नहीं दिया। माइक दबाकर फिर से बोलिए।',
      kn: 'ಕ್ಷಮಿಸಿ, ಸರಿಯಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ಮೈಕ್ ಒತ್ತಿ ಮತ್ತೆ ಹೇಳಿ.',
      te: 'క్షమించండి, సరిగా వినిపించలేదు. మైక్ నొక్కి మళ్ళీ చెప్పండి.',
      ml: 'ക്ഷമിക്കണം, ശരിക്ക് കേട്ടില്ല. മൈക്ക് ടാപ്പ് ചെയ്ത് വീണ്ടും പറയൂ.',
    );
    _appendMessages([ChatMessage(isUser: false, text: msg)], voiceMode: false);
    await SaarthiBridge.speakAndWait(msg, lang.code);
  }

  Future<void> sendMessage(
    String raw, {
    bool fromVoice = false,
    CurriculumTask? curriculumTask,
    String? taskId,
    String? taskTitle,
  }) async {
    var text = raw.trim();
    if (text.isEmpty || _state.sending) return;

    final lang = conversationLanguage.value;
    _setTaskContext(curriculumTask: curriculumTask, taskId: taskId, taskTitle: taskTitle, lang: lang);

    final intercepted = await _tryLocalIntercepts(text, lang);
    if (intercepted == null) return;
    text = intercepted;

    final screenTarget = matchVoiceScreenTarget(text);
    if (screenTarget != null) {
      _openLocalScreen(text, screenTarget, appLanguage.value);
      return;
    }

    if (LessonAgain.matches(text)) {
      final task = LessonAgain.lastVerified(await SaarthiBridge.getTaskOutcomes());
      if (_disposed) return;
      if (task != null) {
        _activeTaskId = task.id;
        _activeTaskTitle = task.titleFor(lang);
        text = task.promptFor(lang);
      }
    }

    await _sendToBackend(text, lang, fromVoice: fromVoice);
  }

  void _setTaskContext({
    CurriculumTask? curriculumTask,
    String? taskId,
    String? taskTitle,
    required AppLanguage lang,
  }) {
    if (curriculumTask != null) {
      _activeTaskId = curriculumTask.id;
      _activeTaskTitle = curriculumTask.titleFor(lang);
    } else if (taskId != null || taskTitle != null) {
      _activeTaskId = taskId;
      _activeTaskTitle = taskTitle;
    } else {
      _activeTaskId = null;
      _activeTaskTitle = null;
    }
  }

  Future<String?> _tryLocalIntercepts(String text, AppLanguage lang) async {
    final ctx = _contextProvider?.call();
    final medFollowUp = _medFollowUp;
    _medFollowUp = false;
    if (medIntercept && ctx != null && ctx.mounted && (medFollowUp || MedIntercept.mightHandle(text))) {
      final med = await liveMedIntercept(ctx).handle(text, lang.code);
      if (_disposed) return null;
      if (med.handled) {
        _medFollowUp = med.expectsAnswer;
        _appendMessages([
          ChatMessage(isUser: true, text: text),
          for (final reply in med.replies) ChatMessage(isUser: false, text: reply, medicine: true),
        ]);
        if (med.expectsAnswer && _state.voiceMode) unawaited(_answerWindow());
        return null;
      }
    }
    if (text.split(RegExp(r'\s+')).length <= _maxCommandWords &&
        await SaarthiBridge.handleVoiceCommand(text)) {
      return null;
    }
    if (ctx != null && ctx.mounted && SharingControl.isStopSharingRequest(text)) {
      _appendMessages([ChatMessage(isUser: true, text: text)]);
      final purged = await liveSharingControl(ctx).stopSharing(source: 'voice');
      if (_disposed) return null;
      _appendMessages([ChatMessage(isUser: false, text: _stopSharingReply(lang, purged != null))]);
      return null;
    }
    if (memoryIntercept && ctx != null && ctx.mounted && MemoryIntercept.mightHandle(text)) {
      final replies = <String>[];
      final outcome = await liveMemoryIntercept(ctx, show: replies.add).handle(text);
      if (_disposed) return null;
      if (outcome.handled && outcome.rewrite == null) {
        _appendMessages([
          ChatMessage(isUser: true, text: text),
          for (final r in replies) ChatMessage(isUser: false, text: r),
        ]);
        return null;
      }
      if (outcome.rewrite != null) return outcome.rewrite!;
    }
    return text;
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

  void _openLocalScreen(String userText, VoiceScreenTarget target, AppLanguage uiLang) {
    final reply = switch (target) {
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
    _appendMessages([
      ChatMessage(isUser: true, text: userText),
      ChatMessage(isUser: false, text: reply),
    ]);
    _onOpenScreen?.call(target);
  }

  Future<void> _sendToBackend(String text, AppLanguage lang, {required bool fromVoice}) async {
    await SaarthiBridge.stopActiveGuidance();
    if (_disposed) return;

    _lastUtterance = text;
    _setState(_state.copyWith(
      messages: [..._state.messages, ChatMessage(isUser: true, text: text)],
      sending: true,
      clearPendingConfirm: true,
    ));

    final timer = _startPreparingBannerTimer(lang);
    final GuidancePlan plan;
    try {
      plan = await api.sendUtterance(text, lang);
    } finally {
      timer?.cancel();
    }
    if (_disposed) return;

    _setState(_state.copyWith(
      sending: false,
      messages: [
        ..._state.messages,
        ChatMessage(
          isUser: false,
          text: plan.replyText,
          plan: plan.steps.isNotEmpty ? plan : null,
          chips: plan.steps.isEmpty ? plan.chips : const [],
        ),
      ],
    ));

    if (fromVoice && plan.replyText.trim().isNotEmpty) {
      await SaarthiBridge.speakAndWait(plan.replyText, lang.code);
      if (_disposed) return;
      if (_state.voiceMode && plan.steps.isEmpty) {
        await _answerWindow();
        return;
      }
      _setState(_state.copyWith(voiceMode: false));
    }

    await _applyConfirmOrLaunch(plan, text, lang, fromVoice: fromVoice);
  }

  Timer? _startPreparingBannerTimer(AppLanguage lang) {
    if (api.isInUnreachableCooldown) return null;
    return Timer(const Duration(milliseconds: 120), () {
      if (_disposed || !_state.sending) return;
      unawaited(SaarthiBridge.showPreparingGuide(
        caption: pickLang(lang,
            en: 'Preparing your step-by-step guide…',
            ta: 'உங்கள் வழிகாட்டியை தயார் செய்கிறேன்…',
            hi: 'आपकी गाइड तैयार कर रहा हूँ…',
            kn: 'ನಿಮ್ಮ ಹಂತ ಹಂತದ ಗೈಡ್ ಸಿದ್ಧಪಡಿಸುತ್ತಿದ್ದೇನೆ…',
            te: 'మీ అడుగు అడుగు గైడ్ సిద్ధం చేస్తున్నాను…',
            ml: 'നിങ്ങളുടെ പടിപടിയായുള്ള ഗൈഡ് തയ്യാറാക്കുന്നു…'),
        language: lang,
      ));
    });
  }

  Future<void> _applyConfirmOrLaunch(
    GuidancePlan plan,
    String text,
    AppLanguage lang, {
    required bool fromVoice,
  }) async {
    final policy = SettingsStore.current.value.alwaysConfirm && !confirmPolicy.alwaysConfirm
        ? ConfirmPolicy(minConfidence: confirmPolicy.minConfidence, alwaysConfirm: true)
        : confirmPolicy;
    final decision = policy.decide(plan, utterance: text);
    if (!decision.confirm) {
      if (plan.steps.isEmpty) unawaited(SaarthiBridge.hidePreparingGuide());
      await _launchPlanGuidance(plan);
      return;
    }
    await SaarthiBridge.hidePreparingGuide();
    if (_disposed) return;
    final taskText = (plan.goal?.trim().isNotEmpty ?? false) ? plan.goal!.trim() : text;
    _setState(_state.copyWith(
      pendingConfirm: PendingConfirmation(plan: plan, taskText: taskText, fromVoice: fromVoice, lang: lang),
    ));
  }

  Future<void> confirmYes() async {
    final pending = _state.pendingConfirm;
    if (pending == null) return;
    _setState(_state.copyWith(clearPendingConfirm: true));
    if (pending.plan.steps.isNotEmpty) {
      await startFloatingGuidance(pending.plan);
    } else if (pending.plan.appPackage != null) {
      await SaarthiBridge.launchPackage(pending.plan.appPackage!);
    }
  }

  Future<void> confirmNo() async {
    final pending = _state.pendingConfirm;
    if (pending == null) return;
    _setState(_state.copyWith(clearPendingConfirm: true));
    if (pending.fromVoice) {
      _setState(_state.copyWith(listening: true));
      await _listenOnce();
    }
  }

  void cancelPlanAt(int index) {
    if (index < 0 || index >= _state.messages.length) return;
    final lang = appLanguage.value;
    final updated = List<ChatMessage>.from(_state.messages);
    updated[index] = ChatMessage(
      isUser: false,
      text: pickLang(
        lang,
        en: 'Okay, cancelled. Ask me anything else.',
        ta: 'சரி, ரத்து செய்யப்பட்டது. வேறு எதுவும் கேளுங்கள்.',
        hi: 'ठीक है, रद्द कर दिया। कुछ और पूछें।',
        kn: 'ಸರಿ, ರದ್ದುಮಾಡಿದೆ. ಬೇರೆ ಏನಾದರೂ ಕೇಳಿ.',
        te: 'సరే, రద్దు చేశాను. ఇంకేమైనా అడగండి.',
        ml: 'ശരി, റദ്ദാക്കി. മറ്റെന്തെങ്കിലും ചോദിക്കൂ.',
      ),
    );
    _setState(_state.copyWith(messages: updated, clearPendingConfirm: true));
  }

  void openOfflinePlan(String prompt) {
    final lang = conversationLanguage.value;
    final plan = api.offlinePlanFor(prompt, lang);
    _lastUtterance = prompt;
    _setState(_state.copyWith(
      isOffline: false,
      messages: [
        ..._state.messages,
        ChatMessage(isUser: true, text: prompt),
        ChatMessage(
          isUser: false,
          text: plan.replyText,
          plan: plan.steps.isNotEmpty ? plan : null,
          chips: plan.steps.isEmpty ? plan.chips : const [],
        ),
      ],
    ));
    unawaited(_launchPlanGuidance(plan));
  }

  Future<void> _launchPlanGuidance(GuidancePlan plan) async {
    if (plan.appPackage != null && plan.launchTargetOnStart) {
      if (plan.steps.isNotEmpty) {
        final started = await startFloatingGuidance(plan);
        if (!started && !_disposed) {
          await SaarthiBridge.launchPackage(plan.appPackage!);
        }
      } else {
        await SaarthiBridge.launchPackage(plan.appPackage!);
      }
    }
  }

  Future<bool> startFloatingGuidance(GuidancePlan plan) async {
    final label = _taskLabelFor(plan);
    final started = await SaarthiBridge.startGuidance(
      steps: plan.steps.map((s) => s.toMap()).toList(),
      language: conversationLanguage.value,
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
      taskId: _activeTaskId,
    );
    if (started && label != null && label.isNotEmpty) {
      unawaited(
        SharedPreferences.getInstance().then((p) => p.setString(kLastTaskPrefKey, label)).catchError((_) => false),
      );
      _onGuidanceStarted?.call();
    }
    if (_disposed) return started;
    if (!started) _showOverlayPermissionSnackBar();
    return started;
  }

  void _showOverlayPermissionSnackBar() {
    final ctx = _contextProvider?.call();
    if (ctx == null || !ctx.mounted) return;
    final lang = appLanguage.value;
    ScaffoldMessenger.of(ctx).showSnackBar(
      SnackBar(
        content: Text(
          pickLang(
            lang,
            en: 'Enable Accessibility or Display over other apps so Saarthi can float outside.',
            ta: 'வெளியில் மிதக்கும் வழிகாட்டி தெரிய Accessibility அல்லது Overlay அனுமதி அளிக்கவும்.',
            hi: 'ऐप के बाहर फ़्लोटिंग गाइड दिखाने के लिए Accessibility या Overlay अनुमति चालू करें।',
            kn: 'ಆಪ್‌ನ ಹೊರಗೆ ತೇಲುವ ಗೈಡ್ ತೋರಿಸಲು Accessibility ಅಥವಾ Overlay ಅನುಮತಿ ಆನ್ ಮಾಡಿ.',
            te: 'యాప్ బయట తేలియాడే గైడ్ చూపించడానికి Accessibility లేదా Overlay అనుమతి ఆన్ చేయండి.',
            ml: 'ആപ്പിന് പുറത്ത് ഫ്ലോട്ടിംഗ് ഗൈഡ് കാണിക്കാൻ Accessibility അല്ലെങ്കിൽ Overlay അനുമതി ഓൺ ചെയ്യൂ.',
          ),
        ),
        action: SnackBarAction(
          label: pickLang(lang, en: 'Enable', ta: 'இயக்கு', hi: 'चालू करें', kn: 'ಆನ್ ಮಾಡಿ', te: 'ఆన్ చేయండి', ml: 'ഓൺ ചെയ്യുക'),
          onPressed: () => SaarthiBridge.openOverlaySettings(),
        ),
      ),
    );
  }

  /// Task title for History and Continue chip: curriculum title -> plan goal -> user prompt -> first step.
  String? _taskLabelFor(GuidancePlan plan) {
    final candidates = [
      _activeTaskTitle,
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

  /// The medicine answer asked a question ("which one?"): the next utterance goes to the phone.
  bool _medFollowUp = false;

  /// After Saarthi asks something: listen once more, unless the setting is off or media plays.
  Future<void> _answerWindow() async {
    if (!SettingsStore.current.value.keepListening) {
      _setState(_state.copyWith(voiceMode: false));
      return;
    }
    if (await SaarthiBridge.isMediaPlaying()) {
      _setState(_state.copyWith(voiceMode: false));
      return;
    }
    if (_disposed) return;
    _setState(_state.copyWith(listening: true));
    if (_medFollowUp) {
      await _listenOnDevice();
      return;
    }
    await _listenOnce();
  }

  /// A medicine follow-up answer ("Thyronorm", "yes"): the phone's own recogniser only, so
  /// medicine speech never goes to cloud speech-to-text.
  Future<void> _listenOnDevice() async {
    final lang = conversationLanguage.value;
    final heard = await SaarthiBridge.recognizeOnDevice(lang.code);
    if (_disposed) return;
    _setState(_state.copyWith(listening: false));
    final text = heard.text?.trim();
    if (text == null || text.isEmpty) {
      _medFollowUp = false;
      _setState(_state.copyWith(voiceMode: false));
      return;
    }
    await sendMessage(text, fromVoice: true);
  }

  /// One short recording for inline confirmation yes/no; null when nothing was heard.
  Future<String?> listenForYesNo() async {
    if (listenForConfirmOverride != null) return listenForConfirmOverride!();
    final lang = conversationLanguage.value;
    final heard = await _hear(lang);
    return heard == null ? null : _textOf(heard, lang);
  }

  Future<VoiceHeard?> _hear(AppLanguage lang) async {
    await api.prepareVoice(lang).timeout(const Duration(seconds: 2), onTimeout: () {});
    return SpeechToText.shared.listen(lang);
  }

  Future<String?> _textOf(VoiceHeard heard, AppLanguage lang) => SpeechToText.shared.textOf(heard, lang);

  void _appendMessages(List<ChatMessage> added, {bool? voiceMode}) {
    _setState(_state.copyWith(
      messages: [..._state.messages, ...added],
      voiceMode: voiceMode,
    ));
  }
}
