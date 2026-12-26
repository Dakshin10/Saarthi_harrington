import 'dart:async';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../companion/companion_bridge.dart';
import '../../companion/family/family_link_api.dart';
import '../../companion/family/family_pair_screen.dart';
import '../../companion/family/family_session_host.dart';
import '../../companion/med/medicines_screen.dart';
import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/conversation_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_glass.dart';
import '../onboarding/onboarding_screen.dart' show kOnboardingDoneKey;
import '../../core/vision_always_on.dart';
import '../../core/speech_to_text.dart';
import '../../core/starter_curriculum.dart';
import '../../core/user_profile.dart';
import '../../core/widget_tap.dart';
import '../confirm/confirm_policy.dart';
import '../conversation/conversation_controller.dart';
import '../conversation/voice_screen_router.dart';
import '../language/language_picker.dart';
import '../preferences/preferences_screen.dart';
import '../voice_session/voice_session_driver.dart';
import 'action_mode_widgets.dart';
import 'home_scenery.dart';
import 'main_header_widgets.dart';
import 'main_talk_widgets.dart';
import 'voice_interaction_view.dart';
import 'widget_request.dart';

/// Main (Talk) screen — the single primary screen for the elder.
/// Holds the big microphone, a box to type in, the Guide | Action switch, and cards for Medicines and
/// Family. Spare height is shared out equally between the groups.
/// Every request, spoken or typed, opens the conversation page ([VoiceInteractionView]) in place of
/// the home layout. It stays part of this screen, so back, the app lifecycle and the session's
/// owner are the same as before; closing it brings the home layout back.
class MainScreen extends StatefulWidget {
  const MainScreen({
    super.key,
    this.accessibilityEnabled,
    this.now,
    this.initialPrompt,
    this.startListening = false,
    this.curriculumTaskId,
    this.curriculumTaskTitle,
    this.controller,
    this.backendApi,
    this.connectivityChecker,
    this.confirmPolicy = const ConfirmPolicy(),
    this.memoryIntercept = true,
    this.medIntercept = true,
    this.familyPolling = true,
    this.familyConnected,
    this.speechToText,
  });

  final bool? accessibilityEnabled;
  final DateTime Function()? now;
  final String? initialPrompt;
  final bool startListening;
  final String? curriculumTaskId;
  final String? curriculumTaskTitle;
  final ConversationController? controller;
  final SaarthiBackendApi? backendApi;
  final Future<bool> Function()? connectivityChecker;
  final ConfirmPolicy confirmPolicy;
  final bool memoryIntercept;
  final bool medIntercept;
  final bool familyPolling;
  final bool? familyConnected;
  final SpeechToText? speechToText;

  @override
  State<MainScreen> createState() => MainScreenState();
}

class MainScreenState extends State<MainScreen> with WidgetsBindingObserver {
  final TextEditingController _textController = TextEditingController();

  /// The type box on the conversation page.
  final TextEditingController _replyController = TextEditingController();
  late final ConversationController _controller;
  late final bool _ownsController;
  FamilySessionHost? _familyHost;

  bool _a11yEnabled = true;
  bool _overlayEnabled = true;
  bool _routeArgsChecked = false;

  /// This screen started the open conversation, so it must end it when it goes away.
  bool _ownsConversation = false;

  /// Done once the phone has said which modes it has and whether the user agreed to Action.
  late Future<void> _modeRead;

  VoiceSessionDriver get _voice => _controller.voice;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _initController();
    _voice.addListener(_onVoiceChanged);
    _textController.addListener(_onTyping);
    _controller.prewarm();
    _familyHost = FamilySessionHost(
      contextProvider: _currentContext,
      onRunLesson: _runFamilyLesson,
      startPolling: widget.familyPolling,
    );
    _refreshPermissions();
    _modeRead = ActionMode.refresh();
    unawaited(VisionAlwaysOn.ensure(setupDoneKey: kOnboardingDoneKey));
    if (widget.familyConnected == null) {
      unawaited(CompanionBridge.refreshLocalFamilyConnected());
    }
    _scheduleInitialActions();
  }

  void _initController() {
    if (widget.controller != null) {
      _controller = widget.controller!;
      _ownsController = false;
    } else if (_hasCustomOverrides) {
      _controller = ConversationController(
        backendApi: widget.backendApi,
        connectivityChecker: widget.connectivityChecker,
        confirmPolicy: widget.confirmPolicy,
        memoryIntercept: widget.memoryIntercept,
        medIntercept: widget.medIntercept,
        speechToText: widget.speechToText,
      );
      _ownsController = true;
    } else {
      _controller = ConversationController.shared;
      _ownsController = false;
    }
    _controller.attachHost(
      contextProvider: _currentContext,
      onOpenScreen: _openVoiceTarget,
    );
  }

  bool get _hasCustomOverrides =>
      widget.backendApi != null ||
      widget.connectivityChecker != null ||
      widget.confirmPolicy != const ConfirmPolicy() ||
      !widget.memoryIntercept ||
      !widget.medIntercept ||
      widget.speechToText != null;

  BuildContext? _currentContext() => mounted ? context : null;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_routeArgsChecked) return;
    _routeArgsChecked = true;
    final args = ModalRoute.of(context)?.settings.arguments;
    if (args is String && args.trim().isNotEmpty && (widget.initialPrompt?.trim().isEmpty ?? true)) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) unawaited(_openVoice(text: args));
      });
    }
  }

  void _scheduleInitialActions() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) unawaited(_startPendingRequest());
    });
    if (widget.initialPrompt != null && widget.initialPrompt!.trim().isNotEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) {
          _controller.setTask(taskId: widget.curriculumTaskId, taskTitle: widget.curriculumTaskTitle);
          unawaited(_openVoice(text: widget.initialPrompt, keepTask: true));
        }
      });
    }
    if (widget.startListening) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) unawaited(_openVoice());
      });
    }
  }

  /// Allows tests or callers to trigger a family lesson offer on the active main screen.
  Future<void> handleFamilyTaskOffer(FamilyTaskOffer offer) async {
    await _familyHost?.offerFamilyTask(offer);
  }

  Future<void> _runFamilyLesson(CurriculumTask task) async {
    if (!mounted) return;
    Navigator.of(context).popUntil((route) => route.isFirst);
    _controller.setTask(task: task);
    unawaited(_openVoice(text: task.promptFor(conversationLanguage.value), keepTask: true));
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _voice.removeListener(_onVoiceChanged);
    if (_ownsConversation) _voice.end();
    _controller.detachHost(_currentContext);
    if (_ownsController) _controller.dispose();
    _familyHost?.dispose();
    _textController.dispose();
    _replyController.dispose();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // `inactive` is not enough: a permission dialog or the notification shade causes it.
    if (state == AppLifecycleState.paused || state == AppLifecycleState.hidden) _endVoice(appInBackground: true);
    if (state == AppLifecycleState.resumed) {
      _controller.onAppResumed();
      _modeRead = ActionMode.refresh(); // the widget's switch may have been moved meanwhile
      _refreshPermissions();
      unawaited(_startPendingRequest());
      unawaited(_familyHost?.refreshNow() ?? Future<void>.value());
    }
  }

  /// What was asked for outside this screen: a tap on a home screen widget, or a request said during
  /// a guide ("actually, open YouTube"), which starts here as a new conversation.
  Future<void> _startPendingRequest() async {
    final tap = WidgetTap.from(await SaarthiBridge.takeWidgetTap());
    if (tap != null) return _startWidgetTap(tap);
    final request = await SaarthiBridge.takePendingRequest();
    if (!mounted || request == null || request.trim().isEmpty) return;
    unawaited(_openVoice(text: request, fromVoice: true));
  }

  /// Goes to the main page, takes over the widget's mode, then listens. An open conversation is ended
  /// first, so two microphones never run.
  Future<void> _startWidgetTap(WidgetTap tap) async {
    await _modeRead;
    final setupDone = await _setupDone();
    if (!mounted) return;
    if (!setupDone) {
      unawaited(Navigator.of(context).pushNamedAndRemoveUntil('/', (_) => false));
      return;
    }
    final page = ModalRoute.of(context);
    Navigator.of(context).popUntil((route) => route == page || route.isFirst);
    _endVoice();
    final mode = tap.mode;
    if (mode != null && !ActionMode.select(mode) && tap.action == null && ActionMode.available.value) {
      await chooseAssistMode(context, appLanguage.value, mode);
      return;
    }
    final action = tap.action;
    if (action == null) return;
    unawaited(SaarthiBridge.stopActiveGuidance());
    if (ActionMode.available.value) unawaited(SaarthiBridge.actionStop(silent: true));
    unawaited(_openVoice(shortcut: action));
  }

  Future<bool> _setupDone() async {
    try {
      return (await SharedPreferences.getInstance()).getBool(kOnboardingDoneKey) ?? false;
    } catch (_) {
      return false;
    }
  }

  /// The one way to start a request. Without [text] it listens at once; with [text] it answers that
  /// request. An open conversation takes the request instead of a second one starting.
  /// A [shortcut] on a widget asks its question first.
  Future<void> _openVoice({
    String? text,
    bool fromVoice = false,
    bool keepTask = false,
    WidgetAction shortcut = WidgetAction.talk,
  }) async {
    if (!keepTask) _controller.setTask();
    final request = text?.trim() ?? '';
    if (!_voice.isOpen) {
      _ownsConversation = true;
      final lang = conversationLanguage.value;
      _voice.open(
        listen: request.isEmpty,
        typed: request.isNotEmpty && !fromVoice,
        question: widgetQuestion(shortcut, lang),
        shapeAnswer: shortcut == WidgetAction.talk ? null : (said) => widgetRequest(shortcut, said, lang),
      );
    }
    if (request.isNotEmpty) _voice.submit(request, fromVoice: fromVoice);
  }

  void _onVoiceChanged() {
    if (!mounted) return;
    if (_voice.isOpen && _voice.closeRequested) {
      _endVoice();
      _voice.takeAfterClose()?.call();
      return;
    }
    setState(() {});
  }

  void _endVoice({bool appInBackground = false}) {
    _ownsConversation = false;
    _voice.end(appInBackground: appInBackground);
    _replyController.clear();
    if (mounted) setState(() {});
  }

  /// A request typed on the conversation page joins the open conversation.
  void _submitReply(String raw) {
    final text = raw.trim();
    if (text.isEmpty) return;
    _replyController.clear();
    FocusScope.of(context).unfocus();
    _voice.submit(text, fromVoice: false);
  }

  /// Shows or hides the type box on the conversation page; showing it closes the microphone.
  void _toggleReplyBox() {
    if (_voice.state.showTypeInput) FocusScope.of(context).unfocus();
    _voice.toggleTypeInput();
  }

  /// "That is not what I said": the heard words go into the type box to be corrected and sent.
  void _editHeard(String heard) {
    _replyController.value = TextEditingValue(
      text: heard,
      selection: TextSelection.collapsed(offset: heard.length),
    );
    if (!_voice.state.showTypeInput) _voice.toggleTypeInput();
  }

  /// Typing instead of talking: the open microphone would only hear the room.
  void _onTyping() {
    if (_textController.text.isNotEmpty && _voice.isOpen && _voice.state.isMicOpen) _endVoice();
  }

  void _tapTalk() => _voice.isOpen ? _voice.tapOrb() : unawaited(_openVoice());

  Future<void> _openMissingPermission() async {
    final status = await SaarthiBridge.getPermissionsStatus();
    final overlayReady = status['overlay'] ?? false;
    await (overlayReady ? SaarthiBridge.openAccessibilitySettings() : SaarthiBridge.openOverlaySettings());
  }

  Future<void> _refreshPermissions() async {
    if (widget.accessibilityEnabled != null) {
      setState(() {
        _a11yEnabled = widget.accessibilityEnabled!;
        _overlayEnabled = widget.accessibilityEnabled!;
      });
      return;
    }
    final status = await SaarthiBridge.getPermissionsStatus();
    if (!mounted) return;
    setState(() {
      _a11yEnabled = status['accessibility'] ?? false;
      _overlayEnabled = status['overlay'] ?? false;
    });
  }

  void _openVoiceTarget(VoiceScreenTarget target) {
    if (!mounted) return;
    switch (target) {
      case VoiceScreenTarget.medicines:
        _openMedicines();
      case VoiceScreenTarget.family:
        _openFamily(appLanguage.value);
      case VoiceScreenTarget.settings:
        _openSettings();
    }
  }

  Future<void> _openMedicines() async {
    _endVoice();
    await Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => const MedicinesScreen()),
    );
  }

  Future<void> _openFamily(AppLanguage lang) async {
    _endVoice();
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => FamilyPairScreen(
          api: SaarthiBackendApi.shared.familyLink(),
          elderName: UserProfileStore.nameOr(
            pickLang(lang,
                en: 'Elder', ta: 'பெரியவர்', hi: 'बुज़ुर्ग', kn: 'ಹಿರಿಯರು', te: 'పెద్దవారు', ml: 'മുതിർന്നവർ'),
          ),
          elderAge: UserProfileStore.current.value.age,
        ),
      ),
    );
    if (widget.familyConnected == null) {
      unawaited(_familyHost?.refreshNow() ?? CompanionBridge.refreshLocalFamilyConnected());
    }
  }

  Future<void> _openSettings() async {
    _endVoice();
    await Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => const PreferencesScreen()),
    );
    if (widget.familyConnected == null) {
      unawaited(_familyHost?.refreshNow() ?? CompanionBridge.refreshLocalFamilyConnected());
    }
  }

  void _submitTyped(String raw) {
    final text = raw.trim();
    if (text.isEmpty) return;
    _textController.clear();
    FocusScope.of(context).unfocus();
    unawaited(_openVoice(text: text));
  }

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<AppLanguage>(
      valueListenable: appLanguage,
      builder: (context, lang, _) => PopScope(
        canPop: !_voice.isOpen,
        onPopInvokedWithResult: (didPop, _) {
          if (!didPop) _endVoice();
        },
        child: SaarthiScaffold(
          body: AnimatedSwitcher(
            duration: SaarthiMotion.reduced(context) ? Duration.zero : SaarthiMotion.base,
            child: _voice.isOpen ? _conversationPage(lang) : _homePage(lang),
          ),
        ),
      ),
    );
  }

  Widget _homePage(AppLanguage lang) => SafeArea(
        key: const ValueKey('home_page'),
        bottom: false,
        child: LayoutBuilder(
          builder: (context, box) => SingleChildScrollView(
            child: ConstrainedBox(
              constraints: BoxConstraints(minHeight: box.maxHeight),
              child: ValueListenableBuilder<bool>(
                valueListenable: ActionMode.available,
                builder: (context, hasActionMode, _) => _page(lang, hasActionMode),
              ),
            ),
          ),
        ),
      );

  Widget _conversationPage(AppLanguage lang) => VoiceInteractionView(
        key: const ValueKey('conversation_page'),
        lang: lang,
        voice: _voice,
        partial: SaarthiBridge.voicePartial,
        level: SaarthiBridge.voiceLevel,
        typeController: _replyController,
        keyboardOpen: MediaQuery.viewInsetsOf(context).bottom > 0,
        onClose: _endVoice,
        onSubmitTyped: _submitReply,
        onToggleKeyboard: _toggleReplyBox,
        onEditRequest: _editHeard,
        onOfflineGuide: (prompt) => _voice.startPrepared(_controller.offlineReply(prompt)),
        onFixPermission: () => unawaited(_openMissingPermission()),
      );

  static const double _sceneShare = 0.12;

  /// The groups from top to bottom, with the village at the foot. On a tall phone the gaps grow
  /// together; on a short one, or with large text, they stay at the minimum and the page scrolls.
  Widget _page(AppLanguage lang, bool hasActionMode) => Column(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        spacing: SaarthiSpace.md,
        children: [
          for (final (i, group) in _groups(lang, hasActionMode).indexed)
            Padding(
              padding: EdgeInsets.fromLTRB(SaarthiSpace.lg, i == 0 ? SaarthiSpace.md : 0, SaarthiSpace.lg, 0),
              child: group,
            ),
          LandscapeFooter(height: MediaQuery.sizeOf(context).height * _sceneShare),
        ],
      );

  List<Widget> _groups(AppLanguage lang, bool hasActionMode) {
    final needsSetup = !_a11yEnabled || !_overlayEnabled;
    return [
      MainTopBar(lang: lang, onSettings: _openSettings),
      _statusRow(lang, ready: !needsSetup),
      MainGreetingHeader(lang: lang, hour: (widget.now ?? DateTime.now)().hour),
      if (needsSetup) MainSetupCard(lang: lang, a11yOff: !_a11yEnabled, overlayOff: !_overlayEnabled),
      Center(child: MainTalkButton(lang: lang, onTap: _tapTalk, level: SaarthiBridge.voiceLevel)),
      MainTypeBox(lang: lang, controller: _textController, onSubmit: _submitTyped),
      if (hasActionMode) ActionModeToggle(lang: lang),
      ValueListenableBuilder<bool>(
        valueListenable: CompanionBridge.familyConnected,
        builder: (context, connected, _) => MainDestinationCards(
          lang: lang,
          familyConnected: widget.familyConnected ?? connected,
          onMedicines: _openMedicines,
          onFamily: () => _openFamily(lang),
        ),
      ),
    ];
  }

  Widget _statusRow(AppLanguage lang, {required bool ready}) => Wrap(
        key: const Key('main_status_row'),
        spacing: SaarthiSpace.sm,
        runSpacing: SaarthiSpace.sm,
        children: [
          MainLanguageChip(lang: lang, onTap: () => showLanguagePicker(context)),
          MainStatusPill(lang: lang, ready: ready),
        ],
      );
}
