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
/// Saarthi is doing, and the sound arcs follow the voice through [level].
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
        radius: _TalkOrb.disc * 0.62,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            _TalkOrb(stage: vs == null ? null : visibleVoiceStage(vs), level: level),
            const SizedBox(height: SaarthiSpace.xs),
            Text(
              status ?? label(lang),
              key: const Key('main_talk_label'),
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 24, fontWeight: FontWeight.w600, color: p.ink, height: 1.25),
            ),
          ],
        ),
      ),
    );
  }
}

/// Terracotta microphone disc inside a frosted glass ring, with soft sound arcs on both sides.
/// The arcs breathe a few times, then rest; while Saarthi listens they follow the voice.
class _TalkOrb extends StatefulWidget {
  const _TalkOrb({required this.stage, required this.level});

  /// Null when no conversation is open.
  final VoiceSessionStage? stage;
  final ValueListenable<double> level;

  static const double width = 300;
  static const double height = 196;
  static const double ring = 188;
  static const double disc = 132;

  @override
  State<_TalkOrb> createState() => _TalkOrbState();
}

class _TalkOrbState extends State<_TalkOrb> with SingleTickerProviderStateMixin {
  static const _breath = Duration(milliseconds: 2400);
  static const _restAfterBreaths = 5;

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
        VoiceSessionStage.understanding => Icons.more_horiz_rounded,
        VoiceSessionStage.speaking => Icons.volume_up_rounded,
        VoiceSessionStage.launching => Icons.open_in_new_rounded,
        _ => Icons.mic_none_rounded,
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
    return SizedBox(
      width: _TalkOrb.width,
      height: _TalkOrb.height,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Positioned.fill(
            child: RepaintBoundary(
              child: CustomPaint(
                painter: SoundArcsPainter(
                  _ctrl,
                  p.accent,
                  gap: _TalkOrb.ring / 2 + 14,
                  level: _listening ? widget.level : null,
                ),
              ),
            ),
          ),
          // Frosted ring around the disc.
          Container(
            width: _TalkOrb.ring,
            height: _TalkOrb.ring,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [glass.frost.first, glass.frost.last.withValues(alpha: 0.35)],
              ),
              border: Border.all(color: glass.rim, width: 1.5),
              boxShadow: [
                BoxShadow(color: glass.glow.withValues(alpha: 0.22), blurRadius: 36, spreadRadius: 2),
              ],
            ),
          ),
          Container(
            width: _TalkOrb.disc,
            height: _TalkOrb.disc,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: RadialGradient(
                center: const Alignment(-0.35, -0.45),
                radius: 1.05,
                colors: [Color.lerp(glass.button.first, glass.glow, 0.35)!, glass.button.first, glass.button.last],
                stops: const [0, 0.55, 1],
              ),
              border: Border.all(color: Colors.white.withValues(alpha: 0.35), width: 1),
              boxShadow: [
                BoxShadow(color: glass.shadow.withValues(alpha: 0.35), blurRadius: 22, offset: const Offset(0, 10)),
              ],
            ),
            child: Icon(_icon, size: 68, color: p.onPrimary),
          ),
        ],
      ),
    );
  }
}

/// Three soft arcs on each side of a round button: "sound". [gap] is the distance from the centre
/// to the first arc. While [level] is given (the microphone is open) the arcs grow with the voice.
class SoundArcsPainter extends CustomPainter {
  SoundArcsPainter(this.t, this.color, {required this.gap, this.level, this.spacing = 22, this.stroke = 3})
      : super(repaint: Listenable.merge([t, level]));

  final Animation<double> t;
  final Color color;
  final double gap;
  final double spacing;
  final double stroke;

  /// How loud the user is (0 to 1) while Saarthi listens; null otherwise.
  final ValueListenable<double>? level;

  static const _alphas = [0.45, 0.28, 0.14];

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final resting = (1 - math.cos(t.value * 2 * math.pi)) / 2;
    final live = level;
    final energy = live == null ? resting * 0.5 : math.max(resting * 0.5, live.value.clamp(0.0, 1.0));
    for (var i = 0; i < _alphas.length; i++) {
      final r = gap + i * spacing + energy * 6;
      final paint = Paint()
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeWidth = stroke
        ..color = color.withValues(alpha: (_alphas[i] + (live == null ? 0 : 0.15)).clamp(0.0, 1.0));
      final sweep = 0.55 - i * 0.08;
      final rect = Rect.fromCircle(center: c, radius: r);
      canvas.drawArc(rect, -sweep / 2, sweep, false, paint);
      canvas.drawArc(rect, math.pi - sweep / 2, sweep, false, paint);
    }
  }

  @override
  bool shouldRepaint(SoundArcsPainter old) => old.color != color || old.level != level || old.gap != gap;
}

/// "Or type what you need…": a slim frosted pill. Enter sends; a small send arrow appears once
/// there is something to send.
class MainTypeBox extends StatelessWidget {
  const MainTypeBox({
    super.key,
    required this.lang,
    required this.controller,
    required this.onSubmit,
    this.fieldKey = const Key('main_type_field'),
    this.sendKey = const Key('main_send_btn'),
    this.autofocus = false,
    this.hint,
  });

  final AppLanguage lang;
  final TextEditingController controller;
  final ValueChanged<String> onSubmit;
  final Key fieldKey;
  final Key sendKey;
  final bool autofocus;
  final String? hint;

  static const double height = 60;

  static String placeholder(AppLanguage lang) => pickLang(
        lang,
        en: 'Or type what you need…',
        ta: 'அல்லது தேவையானதை எழுதுங்கள்…', // NEEDS NATIVE REVIEW
        hi: 'या लिखें, आपको क्या चाहिए…', // NEEDS NATIVE REVIEW
        kn: 'ಅಥವಾ ಬೇಕಾದುದನ್ನು ಬರೆಯಿರಿ…', // NEEDS NATIVE REVIEW
        te: 'లేదా మీకు కావలసింది టైప్ చేయండి…', // NEEDS NATIVE REVIEW
        ml: 'അല്ലെങ്കിൽ വേണ്ടത് ടൈപ്പ് ചെയ്യൂ…', // NEEDS NATIVE REVIEW
      );

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return DecoratedBox(
      decoration: SaarthiGlass.of(context).frostBox(radius: height / 2),
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: height),
        child: Row(
          children: [
            const SizedBox(width: 20),
            ExcludeSemantics(child: Icon(Icons.chat_bubble_outline_rounded, size: 24, color: p.inkMuted)),
            Expanded(
              child: TextField(
                key: fieldKey,
                controller: controller,
                autofocus: autofocus,
                textInputAction: TextInputAction.send,
                onSubmitted: onSubmit,
                style: TextStyle(fontSize: SaarthiType.body, color: p.ink),
                decoration: InputDecoration(
                  hintText: hint ?? placeholder(lang),
                  hintMaxLines: 1,
                  hintStyle: TextStyle(fontSize: SaarthiType.body, fontStyle: FontStyle.italic, color: p.inkMuted),
                  filled: false,
                  border: InputBorder.none,
                  enabledBorder: InputBorder.none,
                  focusedBorder: InputBorder.none,
                  isCollapsed: true,
                  contentPadding: const EdgeInsets.fromLTRB(14, 18, 8, 18),
                ),
              ),
            ),
            ValueListenableBuilder<TextEditingValue>(
              valueListenable: controller,
              // A small arrow inside the pill: faint until there is something to send.
              builder: (context, value, _) => IconButton(
                key: sendKey,
                tooltip: pickLang(lang,
                    en: 'Send', ta: 'அனுப்பு', hi: 'भेजें', kn: 'ಕಳುಹಿಸಿ', te: 'పంపండి', ml: 'അയക്കുക'),
                onPressed: () => onSubmit(controller.text),
                icon: Icon(
                  Icons.send_rounded,
                  size: 22,
                  color: value.text.trim().isEmpty ? p.inkMuted.withValues(alpha: 0.35) : p.primary,
                ),
                style: IconButton.styleFrom(minimumSize: const Size.square(SaarthiSize.minTarget)),
              ),
            ),
            const SizedBox(width: SaarthiSpace.xs),
          ],
        ),
      ),
    );
  }
}
