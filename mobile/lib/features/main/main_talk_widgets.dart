import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';

/// The big round microphone: the one "Talk to Saarthi" button, with its name below it.
/// Screen readers also hear the [hint].
class MainTalkButton extends StatelessWidget {
  const MainTalkButton({super.key, required this.lang, required this.onTap});

  final AppLanguage lang;
  final VoidCallback onTap;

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
    return Semantics(
      button: true,
      label: '${label(lang)}. ${hint(lang)}',
      excludeSemantics: true,
      child: InkResponse(
        key: const Key('primary_action'),
        onTap: onTap,
        radius: _TalkOrb.size * 0.6,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const _TalkOrb(),
            const SizedBox(height: SaarthiSpace.sm),
            Text(
              label(lang),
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

/// Microphone disc inside two soft rings. The rings breathe a few times, then rest.
class _TalkOrb extends StatefulWidget {
  const _TalkOrb();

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
            child: RepaintBoundary(child: CustomPaint(painter: _RingsPainter(_ctrl, p.accent))),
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
            child: Icon(Icons.mic_none_rounded, size: 76, color: p.onPrimary),
          ),
        ],
      ),
    );
  }
}

class _RingsPainter extends CustomPainter {
  _RingsPainter(this.t, this.color) : super(repaint: t);

  final Animation<double> t;
  final Color color;

  /// Ring radius as a share of the orb at rest, how far it grows, and its opacity.
  static const _rings = [(radius: 0.47, grow: 0.03, alpha: 0.16), (radius: 0.41, grow: 0.025, alpha: 0.24)];

  @override
  void paint(Canvas canvas, Size size) {
    final breath = (1 - math.cos(t.value * 2 * math.pi)) / 2;
    for (final ring in _rings) {
      canvas.drawCircle(
        size.center(Offset.zero),
        size.shortestSide * (ring.radius + ring.grow * breath),
        Paint()..color = color.withValues(alpha: ring.alpha),
      );
    }
  }

  @override
  bool shouldRepaint(_RingsPainter old) => old.color != color;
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
