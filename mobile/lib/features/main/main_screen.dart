import 'dart:async';

import 'package:flutter/material.dart';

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
import '../../core/saarthi_ui.dart';
import '../../core/settings_store.dart';
import '../../core/speech_to_text.dart';
import '../../core/starter_curriculum.dart';
import '../../core/user_profile.dart';
import '../confirm/confirm_policy.dart';
import '../conversation/conversation_controller.dart';
import '../conversation/voice_screen_router.dart';
import '../language/language_picker.dart';
import '../preferences/preferences_screen.dart';
import '../voice_session/voice_session_screen.dart';
import 'action_mode_widgets.dart';
import 'main_header_widgets.dart';

/// Main (Talk) screen — the single primary screen for the elder.
/// Holds the mic, the text field and cards for Medicines and Family, plus Settings in the AppBar.
/// Every request, spoken or typed, is handled on the full-screen [VoiceSessionScreen].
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
  late final ConversationController _controller;
  late final bool _ownsController;
  FamilySessionHost? _familyHost;

  bool _a11yEnabled = true;
  bool _overlayEnabled = true;
  bool _routeArgsChecked = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _initController();
    _controller.prewarm();
    _familyHost = FamilySessionHost(
      contextProvider: _currentContext,
      onRunLesson: _runFamilyLesson,
      startPolling: widget.familyPolling,
    );
    _refreshPermissions();
    unawaited(ActionMode.refresh());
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
    _controller.detachHost(_currentContext);
    if (_ownsController) _controller.dispose();
    _familyHost?.dispose();
    _textController.dispose();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _controller.onAppResumed();
      _refreshPermissions();
      unawaited(_startPendingRequest());
      unawaited(_familyHost?.refreshNow() ?? Future<void>.value());
    }
  }

  /// A request said during a guide ("actually, open YouTube") starts here as a new conversation.
  Future<void> _startPendingRequest() async {
    final request = await SaarthiBridge.takePendingRequest();
    if (!mounted || request == null || request.trim().isEmpty) return;
    unawaited(_openVoice(text: request, fromVoice: true));
  }

  /// The one way into the voice screen. Without [text] it listens at once; with [text] it answers
  /// that request. An open voice screen takes the request instead of a second copy opening.
  Future<void> _openVoice({String? text, bool fromVoice = false, bool keepTask = false}) async {
    if (!keepTask) _controller.setTask();
    final voice = _controller.voice;
    final request = text?.trim() ?? '';
    final alreadyOpen = voice.isOpen;
    if (!alreadyOpen) voice.open(listen: request.isEmpty, typed: request.isNotEmpty && !fromVoice);
    if (request.isNotEmpty) voice.submit(request, fromVoice: fromVoice);
    if (alreadyOpen) return;
    await Navigator.of(context).push(voiceSessionRoute(_controller));
    if (mounted) voice.takeAfterClose()?.call();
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
    await Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => const MedicinesScreen()),
    );
  }

  Future<void> _openFamily(AppLanguage lang) async {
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
      builder: (context, lang, _) {
        final p = SaarthiPalette.of(context);
        final needsSetup = !_a11yEnabled || !_overlayEnabled;
        final hour = (widget.now ?? DateTime.now)().hour;
        final bottomInset = MediaQuery.paddingOf(context).bottom;
        final talkLabel = pickLang(lang,
            en: 'Talk to Saarthi',
            ta: 'சாரதியிடம் பேசுங்கள்',
            hi: 'सारथी से बात करें',
            kn: 'ಸಾರಥಿಯೊಂದಿಗೆ ಮಾತನಾಡಿ',
            te: 'సారథితో మాట్లాడండి',
            ml: 'സാരഥിയോട് സംസാരിക്കൂ');
        final typeHint = pickLang(lang,
            en: 'Or type here…',
            ta: 'அல்லது இங்கே தட்டச்சு செய்யவும்…',
            hi: 'या यहाँ लिखें…',
            kn: 'ಅಥವಾ ಇಲ್ಲಿ ಬರೆಯಿರಿ…',
            te: 'లేదా ఇక్కడ టైప్ చేయండి…',
            ml: 'അല്ലെങ്കിൽ ഇവിടെ ടൈപ്പ് ചെയ്യൂ…');

        return Scaffold(
          appBar: AppBar(
            toolbarHeight: 72,
            titleSpacing: SaarthiSpace.lg,
            title: SaarthiWordmark(
              size: 30,
              label: pickLang(lang, en: 'Saarthi', ta: 'சாரதி', hi: 'सारथी', kn: 'ಸಾರಥಿ', te: 'సారథి', ml: 'സാരഥി'),
            ),
            actions: [
              Padding(
                padding: const EdgeInsets.only(right: SaarthiSpace.sm),
                child: SoftIconButton(
                  key: const Key('main_settings_btn'),
                  icon: Icons.settings_outlined,
                  tooltip: pickLang(lang,
                      en: 'Settings',
                      ta: 'அமைப்புகள்',
                      hi: 'सेटिंग्स',
                      kn: 'ಸೆಟ್ಟಿಂಗ್ಸ್',
                      te: 'సెట్టింగ్స్',
                      ml: 'സെറ്റിംഗ്സ്'),
                  onPressed: _openSettings,
                ),
              ),
            ],
          ),
          body: SafeArea(
            top: false,
            bottom: false,
            child: CustomScrollView(
              slivers: [
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.xs, SaarthiSpace.lg, 0),
                  sliver: SliverToBoxAdapter(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Wrap(
                          spacing: SaarthiSpace.sm,
                          runSpacing: SaarthiSpace.sm,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            MainLanguageChip(lang: lang, onTap: () => showLanguagePicker(context)),
                            MainStatusChip(lang: lang, ready: !needsSetup),
                            ValueListenableBuilder<SaarthiSettings>(
                              valueListenable: SettingsStore.current,
                              builder: (context, s, _) =>
                                  s.smartSight ? MainSmartSightChip(lang: lang) : const SizedBox.shrink(),
                            ),
                          ],
                        ),
                        const SizedBox(height: SaarthiSpace.md),
                        MainGreetingHeader(lang: lang, hour: hour),
                        ActionModeToggle(lang: lang),
                        if (needsSetup) ...[
                          const SizedBox(height: SaarthiSpace.md),
                          MainSetupCard(lang: lang, a11yOff: !_a11yEnabled, overlayOff: !_overlayEnabled),
                        ],
                        const SizedBox(height: SaarthiSpace.md),
                        MainTalkButton(
                          label: talkLabel,
                          hint: pickLang(lang,
                              en: 'Tap and speak',
                              ta: 'தட்டி பேசுங்கள்',
                              hi: 'दबाकर बोलिए',
                              kn: 'ಒತ್ತಿ ಮಾತನಾಡಿ',
                              te: 'నొక్కి మాట్లాడండి',
                              ml: 'ടാപ്പ് ചെയ്ത് സംസാരിക്കൂ'),
                          onTap: () => unawaited(_openVoice()),
                        ),
                        const SizedBox(height: SaarthiSpace.md),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                key: const Key('main_type_field'),
                                controller: _textController,
                                textInputAction: TextInputAction.send,
                                onSubmitted: _submitTyped,
                                decoration: InputDecoration(
                                  hintText: typeHint,
                                  filled: true,
                                  fillColor: p.surface,
                                  border: OutlineInputBorder(
                                    borderRadius: BorderRadius.circular(24),
                                    borderSide: BorderSide(color: p.outline),
                                  ),
                                  enabledBorder: OutlineInputBorder(
                                    borderRadius: BorderRadius.circular(24),
                                    borderSide: BorderSide(color: p.outline),
                                  ),
                                  contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                                ),
                              ),
                            ),
                            const SizedBox(width: SaarthiSpace.sm),
                            IconButton.filled(
                              key: const Key('main_send_btn'),
                              tooltip: pickLang(lang,
                                  en: 'Send', ta: 'அனுப்பு', hi: 'भेजें', kn: 'ಕಳುಹಿಸಿ', te: 'పంపండి', ml: 'അയക്കുക'),
                              onPressed: () => _submitTyped(_textController.text),
                              icon: const Icon(Icons.send),
                              style: IconButton.styleFrom(
                                minimumSize: const Size(SaarthiSize.minTarget, SaarthiSize.minTarget),
                                backgroundColor: p.primary,
                                foregroundColor: p.onPrimary,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: SaarthiSpace.md + SaarthiSpace.sm),
                        ValueListenableBuilder<bool>(
                          valueListenable: CompanionBridge.familyConnected,
                          builder: (context, connected, _) => MainDestinationCards(
                            lang: lang,
                            familyConnected: widget.familyConnected ?? connected,
                            onMedicines: _openMedicines,
                            onFamily: () => _openFamily(lang),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                SliverFillRemaining(
                  hasScrollBody: false,
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.end,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const SizedBox(height: SaarthiSpace.lg),
                      const LandscapeFooter(height: 110),
                      if (bottomInset > 0)
                        IgnorePointer(
                          child: ExcludeSemantics(
                            child: Container(
                              height: bottomInset,
                              width: double.infinity,
                              color: const Color(0xFFD9DE9A),
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}
