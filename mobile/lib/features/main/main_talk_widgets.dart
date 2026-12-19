import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';
import '../voice_session/voice_session_types.dart';
import '../voice_session/voice_session_widgets.dart';

/// The big round microphone: the one "Talk to Saarthi" button, with its name below it.
/// Screen readers also hear the [hint]. During a conversation ([session]) the name gives way to what
/// Saarthi is doing, and the rings follow the voice through [level].
class MainTalkButton extends StatelessWidget {
  const MainTalkButton({super.key, required this.lang, required this.onTap, required this.level, this.session});

  final AppLanguage lang;
  final VoidCallback onTap;
  final ValueListenable<double> level;
  final VoiceSessionState? session;

  static String label(AppLanguage lang) => pickLang(lang,
      en: 'Talk to Saarthi',
      ta: 'சாரதியிடம் பேசுங்கள்',
      hi: 'सारथी से बात करें',
      kn: 'ಸಾರಥಿಯೊಂದಿಗೆ ಮಾತನಾಡಿ',
      te: 'సారథితో మాట్లాడండి',
      ml: 'സാരഥിയോട് സംസാരിക്കൂ');

  static String hint(AppLanguage lang) => pickLang(
        lang,
        en: 'Tell me what you want to do',
        ta: 'என்ன செய்ய வேண்டும் என்று சொல்லுங்கள்',
        hi: 'बताइए, आप क्या करना चाहते हैं',
        kn: 'ಏನು ಮಾಡಬೇಕು ಎಂದು ಹೇಳಿ', // NEEDS NATIVE REVIEW
        te: 'ఏం చేయాలో చెప్పండి', // NEEDS NATIVE REVIEW
        ml: 'എന്താണ് ചെയ്യേണ്ടതെന്ന് പറയൂ', // NEEDS NATIVE REVIEW
      );

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final vs = session;
    final status = vs == null ? null : voiceStatusText(vs, lang);
    return Semantics(
      button: true,
      liveRegion: vs != null,
      label: status ?? '${label(lang)}. ${hint(lang)}',
      excludeSemantics: true,
      child: InkResponse(
        key: const Key('primary_action'),
        onTap: onTap,
        radius: _TalkOrb.size * 0.6,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            _TalkOrb(stage: vs == null ? null : visibleVoiceStage(vs), level: level),
            const SizedBox(height: SaarthiSpace.sm),
            Text(
              status ?? label(lang),
              key: const Key('main_talk_label'),
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: SaarthiType.title,
                fontWeight: SaarthiType.bold,
                color: p.ink,
                height: 1.25,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Microphone disc inside two soft rings. The rings breathe a few times, then rest; while Saarthi
/// listens they grow with the voice.
class _TalkOrb extends StatefulWidget {
  const _TalkOrb({required this.stage, required this.level});

  /// Null when no conversation is open.
  final VoiceSessionStage? stage;
  final ValueListenable<double> level;

  static const double size = 192;

  @override
  State<_TalkOrb> createState() => _TalkOrbState();
}

class _TalkOrbState extends State<_TalkOrb> with SingleTickerProviderStateMixin {
  static const _breath = Duration(milliseconds: 2400);
  static const _restAfterBreaths = 5;
  static const double _disc = 134;

  late final AnimationController _ctrl = AnimationController(vsync: this, duration: _breath);
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (SaarthiMotion.reduced(context)) {
      _ctrl
        ..stop()
        ..value = 0;
    } else if (!_started) {
      _started = true;
      _ctrl.repeat(count: _restAfterBreaths);
    }
  }

  bool get _listening => widget.stage == VoiceSessionStage.listening;

  IconData get _icon => switch (widget.stage) {
        VoiceSessionStage.listening || VoiceSessionStage.choosing => Icons.mic_rounded,
        VoiceSessionStage.understanding => Icons.more_horiz_rounded,
        VoiceSessionStage.speaking => Icons.volume_up_rounded,
        VoiceSessionStage.launching => Icons.open_in_new_rounded,
        VoiceSessionStage.idle || VoiceSessionStage.ended || null => Icons.mic_none_rounded,
      };

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    return SizedBox.square(
      dimension: _TalkOrb.size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Positioned.fill(
            child: RepaintBoundary(
              child: CustomPaint(
                painter: _RingsPainter(_ctrl, p.accent, level: _listening ? widget.level : null),
              ),
            ),
          ),
          Container(
            width: _disc,
            height: _disc,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: p.primary,
              boxShadow: [
                BoxShadow(color: glass.shadow.withValues(alpha: 0.35), blurRadius: 18, offset: const Offset(0, 8)),
              ],
            ),
            child: Icon(_icon, size: 76, color: p.onPrimary),
          ),
        ],
      ),
    );
  }
}

class _RingsPainter extends CustomPainter {
  _RingsPainter(this.t, this.color, {this.level}) : super(repaint: Listenable.merge([t, level]));

  final Animation<double> t;
  final Color color;

  /// How loud the user is (0 to 1) while Saarthi listens; null otherwise.
  final ValueListenable<double>? level;

  /// Extra ring strength while listening, so a quiet open mic still looks awake.
  static const double _liveAlpha = 0.14;

  /// Ring radius as a share of the orb at rest, how far it grows, and its opacity.
  static const _rings = [(radius: 0.47, grow: 0.03, alpha: 0.16), (radius: 0.41, grow: 0.025, alpha: 0.24)];

  @override
  void paint(Canvas canvas, Size size) {
    final resting = (1 - math.cos(t.value * 2 * math.pi)) / 2;
    final live = level;
    final breath = live == null ? resting : math.max(resting, live.value.clamp(0.0, 1.0));
    final extra = live == null ? 0.0 : _liveAlpha;
    for (final ring in _rings) {
      canvas.drawCircle(
        size.center(Offset.zero),
        size.shortestSide * (ring.radius + ring.grow * breath),
        Paint()..color = color.withValues(alpha: ring.alpha + extra),
      );
    }
  }

  @override
  bool shouldRepaint(_RingsPainter old) => old.color != color || old.level != level;
}

/// "Or type here…": always open, with the send button beside it.
class MainTypeBox extends StatelessWidget {
  const MainTypeBox({super.key, required this.lang, required this.controller, required this.onSubmit});

  final AppLanguage lang;
  final TextEditingController controller;
  final ValueChanged<String> onSubmit;

  static const double _radius = 28;
  static const double _sendSize = 50;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final field = TextField(
      key: const Key('main_type_field'),
      controller: controller,
      textInputAction: TextInputAction.send,
      onSubmitted: onSubmit,
      style: TextStyle(fontSize: SaarthiType.body, color: p.ink),
      decoration: InputDecoration(
        hintText: pickLang(
          lang,
          en: 'Or type here…',
          ta: 'அல்லது இங்கே எழுதுங்கள்…',
          hi: 'या यहाँ लिखें…',
          kn: 'ಅಥವಾ ಇಲ್ಲಿ ಬರೆಯಿರಿ…', // NEEDS NATIVE REVIEW
          te: 'లేదా ఇక్కడ టైప్ చేయండి…', // NEEDS NATIVE REVIEW
          ml: 'അല്ലെങ്കിൽ ഇവിടെ ടൈപ്പ് ചെയ്യൂ…', // NEEDS NATIVE REVIEW
        ),
        hintMaxLines: 1,
        hintStyle: TextStyle(fontSize: SaarthiType.body, color: p.inkMuted),
        filled: true,
        fillColor: p.surface,
        border: _edge(p.outline),
        enabledBorder: _edge(p.outline),
        focusedBorder: _edge(p.primary, width: 2),
        contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
      ),
    );
    return Row(
      children: [
        Expanded(child: field),
        const SizedBox(width: SaarthiSpace.sm),
        _sendButton(p),
      ],
    );
  }

  Widget _sendButton(SaarthiPalette p) => IconButton(
        key: const Key('main_send_btn'),
        tooltip: pickLang(lang, en: 'Send', ta: 'அனுப்பு', hi: 'भेजें', kn: 'ಕಳುಹಿಸಿ', te: 'పంపండి', ml: 'അയക്കുക'),
        onPressed: () => onSubmit(controller.text),
        icon: Icon(Icons.send_rounded, size: 24, color: p.onPrimary),
        style: IconButton.styleFrom(
          backgroundColor: p.primary,
          fixedSize: const Size.square(_sendSize),
          minimumSize: const Size.square(_sendSize),
        ),
      );

  static OutlineInputBorder _edge(Color color, {double width = 1}) => OutlineInputBorder(
        borderRadius: BorderRadius.circular(_radius),
        borderSide: BorderSide(color: color, width: width),
      );
}
