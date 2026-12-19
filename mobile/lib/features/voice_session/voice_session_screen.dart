import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_glass.dart';
import '../../core/step_checklist.dart';
import '../../core/talk_dock.dart';
import '../conversation/conversation_controller.dart';
import '../main/action_mode_widgets.dart';
import 'action_plan.dart';
import 'voice_confirm_card.dart';
import 'voice_session_driver.dart';
import 'voice_session_types.dart';
import 'voice_session_widgets.dart';

/// Closes without an animation: by then a guide may already be open in another app, and the old
/// screen must not be seen sliding away when the user comes back.
Route<void> voiceSessionRoute(ConversationController controller) => PageRouteBuilder<void>(
      settings: const RouteSettings(name: 'voice_session'),
      transitionDuration: const Duration(milliseconds: 180),
      reverseTransitionDuration: Duration.zero,
      pageBuilder: (_, __, ___) => VoiceSessionScreen(controller: controller),
      transitionsBuilder: (_, animation, __, child) => FadeTransition(opacity: animation, child: child),
    );

/// The full-screen voice conversation: the user's live caption, Saarthi's latest words with up to
/// three answer buttons, and the flower. Guide steps are never listed here.
class VoiceSessionScreen extends StatefulWidget {
  const VoiceSessionScreen({super.key, required this.controller});

  final ConversationController controller;

  @override
  State<VoiceSessionScreen> createState() => _VoiceSessionScreenState();
}

class _VoiceSessionScreenState extends State<VoiceSessionScreen> with WidgetsBindingObserver {
  final TextEditingController _typeCtrl = TextEditingController();
  bool _closing = false;

  VoiceSessionDriver get _voice => widget.controller.voice;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _voice.addListener(_onVoiceChanged);
    // A typed "bye" can end the conversation before this screen is up.
    WidgetsBinding.instance.addPostFrameCallback((_) => _onVoiceChanged());
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _voice.removeListener(_onVoiceChanged);
    _voice.end();
    _typeCtrl.dispose();
    super.dispose();
  }

  /// `inactive` is not enough to close: a permission dialog or the notification shade causes it.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused || state == AppLifecycleState.hidden) _close(appInBackground: true);
  }

  void _onVoiceChanged() {
    if (!mounted || _closing) return;
    if (_voice.closeRequested) {
      _close();
      return;
    }
    setState(() {});
  }

  /// Removes this screen only, even when an emergency card is showing on top of it.
  void _close({bool appInBackground = false}) {
    if (_closing) return;
    _closing = true;
    _voice.end(appInBackground: appInBackground);
    final route = ModalRoute.of(context);
    if (route == null || !route.isActive) return;
    if (route.isCurrent) {
      Navigator.of(context).pop();
    } else {
      Navigator.of(context).removeRoute(route);
    }
  }

  void _submitTyped() {
    final text = _typeCtrl.text.trim();
    if (text.isEmpty) return;
    _typeCtrl.clear();
    _voice.submit(text, fromVoice: false);
  }

  Future<void> _openMissingPermission() async {
    final status = await SaarthiBridge.getPermissionsStatus();
    final overlayReady = status['overlay'] ?? false;
    await (overlayReady ? SaarthiBridge.openAccessibilitySettings() : SaarthiBridge.openOverlaySettings());
  }

  /// "Do it for me" is starting: show what will happen before the other app opens.
  bool _startsAction(VoiceSessionState vs) =>
      ActionMode.active && (vs.launchAfterSpeech || vs.stage == VoiceSessionStage.launching);

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<AppLanguage>(
      valueListenable: appLanguage,
      builder: (context, lang, _) {
        final vs = _voice.state;
        return SaarthiScaffold(
          body: SafeArea(
            child: Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.lg, SaarthiSpace.xl, SaarthiSpace.sm),
                  child: VoiceSessionTopBar(lang: lang, onClose: _close),
                ),
                Expanded(child: _scrollBody(lang, vs.isOffline ? _offline(lang) : _conversation(lang, vs))),
                if (!vs.isOffline) _dock(lang, vs),
              ],
            ),
          ),
        );
      },
    );
  }

  /// The conversation. The flower sits at the bottom when there is room to spare.
  Widget _scrollBody(AppLanguage lang, ({Widget words, Widget? flower}) parts) {
    const padding = EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.sm, SaarthiSpace.xl, SaarthiSpace.sm);
    return LayoutBuilder(
      builder: (context, constraints) => SingleChildScrollView(
        padding: padding,
        child: ConstrainedBox(
          constraints: BoxConstraints(
            minHeight: (constraints.maxHeight - padding.vertical).clamp(0.0, double.infinity),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (ActionMode.active) ...[
                    Align(alignment: AlignmentDirectional.centerEnd, child: ActionModeBadge(lang: lang)),
                    const SizedBox(height: SaarthiSpace.lg),
                  ],
                  parts.words,
                ],
              ),
              if (parts.flower != null) parts.flower!,
            ],
          ),
        ),
      ),
    );
  }

  Widget _dock(AppLanguage lang, VoiceSessionState vs) => TalkDock(
        lang: lang,
        typing: vs.showTypeInput,
        controller: _typeCtrl,
        micTooltip: voiceStageLabel(vs.isMicOpen ? VoiceSessionStage.listening : VoiceSessionStage.idle, lang),
        onMic: _voice.tapOrb,
        onToggleTyping: _voice.toggleTypeInput,
        onSubmit: _submitTyped,
        micKey: const Key('voice_session_mic'),
        toggleKey: const Key('voice_session_type_toggle'),
        fieldKey: const Key('voice_session_type_field'),
        sendKey: const Key('voice_session_type_send'),
      );

  ({Widget words, Widget? flower}) _offline(AppLanguage lang) => (
        words: VoiceSessionOfflinePanel(
          lang: lang,
          onSelect: (prompt) => _voice.startPrepared(widget.controller.offlineReply(prompt)),
        ),
        flower: null,
      );

  ({Widget words, Widget? flower}) _conversation(AppLanguage lang, VoiceSessionState vs) {
    final listening = vs.isMicOpen || vs.transcribing;
    final asking = vs.choosingYesNo && vs.choices.length == 2;
    // Under a question, an empty "say what you need" box would only distract.
    final showCaption = vs.choices.isEmpty || listening || vs.userCaption.isNotEmpty;
    const gap = SizedBox(height: SaarthiSpace.md);
    final pill = VoiceStatusPill(state: vs, lang: lang);
    final words = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (!asking) ...[pill, gap],
        if (showCaption) ...[
          VoiceSessionCaption(
            listening: listening,
            lang: lang,
            finalCaption: vs.userCaption,
            partial: SaarthiBridge.voicePartial,
          ),
          gap,
        ],
        if (!asking) _answer(lang, vs),
        if (vs.permissionMissing) ...[
          gap,
          VoiceSessionPermissionButton(lang: lang, onTap: () => unawaited(_openMissingPermission())),
        ],
      ],
    );
    final flower = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (asking) _question(lang, vs),
        Center(
          child: VoiceSessionOrb(state: vs, lang: lang, level: SaarthiBridge.voiceLevel, onTap: _voice.tapOrb),
        ),
        if (asking) pill,
      ],
    );
    return (words: words, flower: flower);
  }

  /// The funnel reaches into the empty space above the flower.
  static const double _funnelHeight = 110, _funnelOverlap = 40;

  Widget _question(AppLanguage lang, VoiceSessionState vs) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          VoiceConfirmCard(
            question: VoiceSessionPrompt(lang: lang, text: vs.promptText, textAlign: TextAlign.center),
            choices: vs.choices,
            onPick: _voice.tapChoice,
          ),
          const SizedBox(
            height: _funnelHeight - _funnelOverlap,
            child: OverflowBox(
              alignment: Alignment.topCenter,
              minHeight: _funnelHeight,
              maxHeight: _funnelHeight,
              child: CardFunnel(height: _funnelHeight),
            ),
          ),
        ],
      );

  Widget _answer(AppLanguage lang, VoiceSessionState vs) => Container(
        padding: const EdgeInsets.all(20),
        decoration: SaarthiGlass.of(context).paneBox(),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            VoiceSessionPrompt(lang: lang, text: vs.promptText),
            if (_startsAction(vs)) ...[
              const SizedBox(height: SaarthiSpace.md),
              StepChecklist(
                key: const Key('voice_action_plan'),
                steps: actionPlanSteps(vs.userCaption, lang, started: vs.stage == VoiceSessionStage.launching),
              ),
            ],
            if (vs.choices.isNotEmpty) ...[
              const SizedBox(height: SaarthiSpace.lg),
              VoiceSessionChoices(choices: vs.choices, onPick: _voice.tapChoice),
            ],
          ],
        ),
      );
}
