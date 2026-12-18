import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../conversation/conversation_controller.dart';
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

/// The full-screen voice conversation: Saarthi's latest words, the orb, the user's live caption
/// and up to three answer buttons. Guide steps are never listed here.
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

  @override
  Widget build(BuildContext context) {
    const padding = EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.md, SaarthiSpace.lg, SaarthiSpace.xl);
    return ValueListenableBuilder<AppLanguage>(
      valueListenable: appLanguage,
      builder: (context, lang, _) => Scaffold(
        backgroundColor: SaarthiPalette.of(context).bg,
        body: SafeArea(
          child: LayoutBuilder(
            builder: (context, constraints) => SingleChildScrollView(
              padding: padding,
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  minHeight: (constraints.maxHeight - padding.vertical).clamp(0.0, double.infinity),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: _content(lang, _voice.state),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  /// Top bar, conversation, and "Type instead", spread over the height of the screen.
  List<Widget> _content(AppLanguage lang, VoiceSessionState vs) => [
        VoiceSessionTopBar(lang: lang, onClose: _close),
        Padding(
          padding: const EdgeInsets.symmetric(vertical: SaarthiSpace.lg),
          child: vs.isOffline ? _offline(lang) : _conversation(lang, vs),
        ),
        if (!vs.isOffline)
          VoiceSessionTypeBox(
            lang: lang,
            open: vs.showTypeInput,
            controller: _typeCtrl,
            onToggle: _voice.toggleTypeInput,
            onSubmit: _submitTyped,
          )
        else
          const SizedBox.shrink(),
      ];

  Widget _offline(AppLanguage lang) => VoiceSessionOfflinePanel(
        lang: lang,
        onSelect: (prompt) => _voice.startPrepared(widget.controller.offlineReply(prompt)),
      );

  Widget _conversation(AppLanguage lang, VoiceSessionState vs) {
    final listening = vs.isMicOpen || vs.transcribing;
    // Under a question, an empty "say what you need" box would only distract.
    final showCaption = vs.choices.isEmpty || listening || vs.userCaption.isNotEmpty;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        VoiceSessionPrompt(lang: lang, text: vs.promptText),
        const SizedBox(height: SaarthiSpace.lg),
        Center(
          child: VoiceSessionOrb(state: vs, lang: lang, level: SaarthiBridge.voiceLevel, onTap: _voice.tapOrb),
        ),
        if (showCaption) ...[
          const SizedBox(height: SaarthiSpace.lg),
          VoiceSessionCaption(
            listening: listening,
            lang: lang,
            finalCaption: vs.userCaption,
            partial: SaarthiBridge.voicePartial,
          ),
        ],
        if (vs.choices.isNotEmpty) ...[
          const SizedBox(height: SaarthiSpace.lg),
          VoiceSessionChoices(choices: vs.choices, onPick: _voice.tapChoice),
        ],
        if (vs.permissionMissing) ...[
          const SizedBox(height: SaarthiSpace.md),
          VoiceSessionPermissionButton(lang: lang, onTap: () => unawaited(_openMissingPermission())),
        ],
      ],
    );
  }
}
