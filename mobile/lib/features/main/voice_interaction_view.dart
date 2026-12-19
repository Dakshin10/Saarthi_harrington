import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';
import '../voice_session/voice_session_driver.dart';
import '../voice_session/voice_session_types.dart';
import '../voice_session/voice_session_widgets.dart';
import 'action_mode_widgets.dart';
import 'home_conversation.dart';
import 'main_header_widgets.dart';
import 'main_talk_widgets.dart';

/// The conversation page the microphone opens: a slim header (back, Saarthi, what it is doing, the
/// mode), the conversation filling the middle, and light controls at the foot (keyboard, a small
/// microphone, close). It is drawn by the main screen while a conversation is open, so the main
/// screen's lifecycle and back handling stay in charge of the session.
class VoiceInteractionView extends StatelessWidget {
  const VoiceInteractionView({
    super.key,
    required this.lang,
    required this.voice,
    required this.partial,
    required this.level,
    required this.typeController,
    required this.keyboardOpen,
    required this.onClose,
    required this.onSubmitTyped,
    required this.onToggleKeyboard,
    required this.onEditRequest,
    required this.onOfflineGuide,
    required this.onFixPermission,
  });

  final AppLanguage lang;
  final VoiceSessionDriver voice;
  final ValueListenable<String> partial;
  final ValueListenable<double> level;
  final TextEditingController typeController;

  /// The on-screen keyboard is up: the foot decoration steps aside.
  final bool keyboardOpen;
  final VoidCallback onClose;
  final ValueChanged<String> onSubmitTyped;
  final VoidCallback onToggleKeyboard;
  final ValueChanged<String> onEditRequest;
  final ValueChanged<String> onOfflineGuide;
  final VoidCallback onFixPermission;

  static String typeHint(AppLanguage lang) => pickLang(
        lang,
        en: 'Type your request…',
        ta: 'உங்கள் கோரிக்கையை எழுதுங்கள்…', // NEEDS NATIVE REVIEW
        hi: 'अपनी बात लिखें…', // NEEDS NATIVE REVIEW
        kn: 'ನಿಮ್ಮ ವಿನಂತಿಯನ್ನು ಬರೆಯಿರಿ…', // NEEDS NATIVE REVIEW
        te: 'మీ అభ్యర్థనను టైప్ చేయండి…', // NEEDS NATIVE REVIEW
        ml: 'നിങ്ങളുടെ ആവശ്യം ടൈപ്പ് ചെയ്യൂ…', // NEEDS NATIVE REVIEW
      );

  @override
  Widget build(BuildContext context) {
    final vs = voice.state;
    final bottomInset = MediaQuery.paddingOf(context).bottom;
    final typing = vs.showTypeInput && !vs.isMicOpen;
    return Stack(
      key: const Key('voice_interaction_view'),
      children: [
        if (!keyboardOpen)
          Positioned(
            left: 0,
            right: 0,
            bottom: 0,
            child: WaveFooter(height: _VoiceControls.height * 0.55 + bottomInset),
          ),
        Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SafeArea(
              bottom: false,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.md, SaarthiSpace.lg, SaarthiSpace.sm),
                child: _header(context, vs),
              ),
            ),
            Expanded(
              child: HomeConversation(
                lang: lang,
                voice: voice,
                partial: partial,
                onOfflineGuide: onOfflineGuide,
                onFixPermission: onFixPermission,
                onEditRequest: onEditRequest,
              ),
            ),
            if (typing)
              Padding(
                padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, 0, SaarthiSpace.lg, SaarthiSpace.sm),
                child: MainTypeBox(
                  lang: lang,
                  controller: typeController,
                  onSubmit: onSubmitTyped,
                  fieldKey: const Key('voice_type_field'),
                  sendKey: const Key('voice_send_btn'),
                  autofocus: true,
                  hint: typeHint(lang),
                ),
              ),
            Padding(
              padding: EdgeInsets.fromLTRB(SaarthiSpace.xl, 0, SaarthiSpace.xl, keyboardOpen ? 0 : bottomInset),
              child: _VoiceControls(
                lang: lang,
                state: vs,
                level: level,
                typing: typing,
                onMic: voice.tapOrb,
                onKeyboard: onToggleKeyboard,
                onClose: onClose,
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _header(BuildContext context, VoiceSessionState vs) => Row(
        children: [
          SaarthiRoundButton(
            key: const Key('voice_session_back'),
            icon: Icons.arrow_back_ios_new_rounded,
            size: 52,
            tooltip: MaterialLocalizations.of(context).backButtonTooltip,
            onPressed: onClose,
          ),
          const SizedBox(width: SaarthiSpace.md),
          Expanded(
            child: SaarthiTitle(
              lang: lang,
              subtitle: voiceStatusText(vs, lang),
              subtitleKey: const Key('voice_status'),
              liveSubtitle: true,
              flower: 44,
              nameSize: 26,
            ),
          ),
          const SizedBox(width: SaarthiSpace.sm),
          Flexible(child: AssistModePill(lang: lang)),
        ],
      );
}

/// Keyboard on the left, a small glass microphone in the middle, close on the right.
class _VoiceControls extends StatelessWidget {
  const _VoiceControls({
    required this.lang,
    required this.state,
    required this.level,
    required this.typing,
    required this.onMic,
    required this.onKeyboard,
    required this.onClose,
  });

  final AppLanguage lang;
  final VoiceSessionState state;
  final ValueListenable<double> level;
  final bool typing;
  final VoidCallback onMic;
  final VoidCallback onKeyboard;
  final VoidCallback onClose;

  static const double height = 112;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: height,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          SaarthiRoundButton(
            key: const Key('voice_keyboard_btn'),
            icon: typing ? Icons.keyboard_hide_outlined : Icons.keyboard_alt_outlined,
            tooltip: pickLang(lang,
                en: 'Type instead',
                ta: 'எழுதி அனுப்பு',
                hi: 'लिखकर बताएँ',
                kn: 'ಬರೆದು ತಿಳಿಸಿ',
                te: 'టైప్ చేయండి',
                ml: 'ടൈപ്പ് ചെയ്യൂ'), // ta–ml: NEEDS NATIVE REVIEW
            onPressed: onKeyboard,
          ),
          _CompactMic(lang: lang, state: state, level: level, onTap: onMic),
          SaarthiRoundButton(
            key: const Key('voice_session_close'),
            icon: Icons.close_rounded,
            tooltip: pickLang(
              lang,
              en: 'Stop talking',
              ta: 'பேச்சை நிறுத்து',
              hi: 'बातचीत बंद करें',
              kn: 'ಮಾತು ನಿಲ್ಲಿಸಿ', // NEEDS NATIVE REVIEW
              te: 'మాట్లాడటం ఆపండి', // NEEDS NATIVE REVIEW
              ml: 'സംസാരം നിർത്തുക', // NEEDS NATIVE REVIEW
            ),
            onPressed: onClose,
          ),
        ],
      ),
    );
  }
}

/// A small frosted microphone with sound arcs that move only while Saarthi listens or speaks.
class _CompactMic extends StatefulWidget {
  const _CompactMic({required this.lang, required this.state, required this.level, required this.onTap});

  final AppLanguage lang;
  final VoiceSessionState state;
  final ValueListenable<double> level;
  final VoidCallback onTap;

  static const double button = 76;
  static const double halo = 96;

  @override
  State<_CompactMic> createState() => _CompactMicState();
}

class _CompactMicState extends State<_CompactMic> with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl = AnimationController(vsync: this, duration: SaarthiMotion.pulse * 2);

  VoiceSessionStage get _stage => visibleVoiceStage(widget.state);
  bool get _live => _stage == VoiceSessionStage.listening || _stage == VoiceSessionStage.speaking;

  void _sync() {
    if (_live && !SaarthiMotion.reduced(context)) {
      if (!_ctrl.isAnimating) _ctrl.repeat();
    } else {
      _ctrl
        ..stop()
        ..value = 0;
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(_CompactMic old) {
    super.didUpdateWidget(old);
    _sync();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  IconData get _icon => switch (_stage) {
        VoiceSessionStage.listening => Icons.mic_rounded,
        VoiceSessionStage.understanding => Icons.more_horiz_rounded,
        VoiceSessionStage.speaking => Icons.volume_up_rounded,
        VoiceSessionStage.launching => Icons.open_in_new_rounded,
        _ => Icons.mic_none_rounded,
      };

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    final listening = _stage == VoiceSessionStage.listening;
    return Semantics(
      button: true,
      liveRegion: true,
      label: voiceStatusText(widget.state, widget.lang),
      excludeSemantics: true,
      child: SizedBox(
        width: 200,
        height: _VoiceControls.height,
        child: Stack(
          alignment: Alignment.center,
          children: [
            Positioned.fill(
              child: RepaintBoundary(
                child: CustomPaint(
                  painter: SoundArcsPainter(
                    _ctrl,
                    p.accent,
                    gap: _CompactMic.halo / 2 + 8,
                    spacing: 12,
                    stroke: 2.5,
                    level: listening ? widget.level : null,
                  ),
                ),
              ),
            ),
            Container(
              width: _CompactMic.halo,
              height: _CompactMic.halo,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: glass.frost.last.withValues(alpha: 0.35),
                border: Border.all(color: glass.rim.withValues(alpha: 0.7)),
                boxShadow: [
                  BoxShadow(color: glass.glow.withValues(alpha: listening ? 0.35 : 0.18), blurRadius: 24),
                ],
              ),
            ),
            Material(
              type: MaterialType.transparency,
              child: InkResponse(
                key: const Key('voice_mic_btn'),
                onTap: widget.onTap,
                radius: _CompactMic.button / 2,
                child: Container(
                  width: _CompactMic.button,
                  height: _CompactMic.button,
                  decoration: glass.frostBox(
                    radius: _CompactMic.button / 2,
                    colors: listening ? glass.peach : null,
                  ),
                  child: Icon(_icon, size: 36, color: p.primary),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Two soft peach waves along the foot of the conversation page. Their colour runs on under the
/// system navigation bar.
class WaveFooter extends StatelessWidget {
  const WaveFooter({super.key, required this.height});

  final double height;

  @override
  Widget build(BuildContext context) => IgnorePointer(
        child: ExcludeSemantics(
          child: SizedBox(
            height: height,
            width: double.infinity,
            child: CustomPaint(painter: _WavePainter(SaarthiGlass.of(context))),
          ),
        ),
      );
}

class _WavePainter extends CustomPainter {
  const _WavePainter(this.glass);

  final SaarthiGlass glass;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    Path wave(double y0, double c1x, double c1y, double c2x, double c2y, double y1) => Path()
      ..moveTo(0, h * y0)
      ..cubicTo(w * c1x, h * c1y, w * c2x, h * c2y, w, h * y1)
      ..lineTo(w, h)
      ..lineTo(0, h)
      ..close();
    canvas.drawPath(wave(0.25, 0.3, -0.05, 0.6, 0.45, 0.2), Paint()..color = glass.blush.withValues(alpha: 0.45));
    canvas.drawPath(wave(0.55, 0.35, 0.3, 0.7, 0.75, 0.45), Paint()..color = glass.blush.withValues(alpha: 0.75));
  }

  @override
  bool shouldRepaint(_WavePainter old) => old.glass != glass;
}
