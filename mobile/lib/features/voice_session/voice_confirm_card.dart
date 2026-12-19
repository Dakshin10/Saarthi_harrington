import 'package:flutter/material.dart';

import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';

/// A yes/no question on a raised, glowing card: "No" on the left, "Yes" on the right.
/// [choices] keeps the order used by the conversation: 0 is yes, 1 is no.
class VoiceConfirmCard extends StatelessWidget {
  const VoiceConfirmCard({super.key, required this.question, required this.choices, required this.onPick});

  final Widget question;
  final List<String> choices;
  final void Function(int index, String label) onPick;

  // The style sits on the Text: a button textStyle would drop the app's language fonts.
  static const _label = TextStyle(fontSize: 20, fontWeight: FontWeight.w700);
  static const _size = Size.fromHeight(64);
  static const _inset = EdgeInsets.symmetric(horizontal: SaarthiSpace.md, vertical: SaarthiSpace.md);

  @override
  Widget build(BuildContext context) {
    final bigText = MediaQuery.textScalerOf(context).scale(10) > 14;
    final yes = _yes();
    final no = _no(context);
    return Container(
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.xxl, SaarthiSpace.xl, SaarthiSpace.xl),
      decoration: SaarthiGlass.of(context).sheetBox(),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          question,
          const SizedBox(height: SaarthiSpace.xl),
          if (bigText) ...[
            yes,
            const SizedBox(height: SaarthiSpace.md),
            no,
          ] else
            Row(
              children: [
                Expanded(flex: 7, child: no),
                const SizedBox(width: SaarthiSpace.lg),
                Expanded(flex: 8, child: yes),
              ],
            ),
        ],
      ),
    );
  }

  Widget _yes() => FilledButton(
        key: const Key('voice_session_choice_0'),
        onPressed: () => onPick(0, choices[0]),
        style: FilledButton.styleFrom(minimumSize: _size, padding: _inset),
        child: Text(choices[0], textAlign: TextAlign.center, style: _label),
      );

  Widget _no(BuildContext context) => OutlinedButton(
        key: const Key('voice_session_choice_1'),
        onPressed: () => onPick(1, choices[1]),
        style: OutlinedButton.styleFrom(
          minimumSize: _size,
          padding: _inset,
          foregroundColor: SaarthiPalette.of(context).ink,
        ),
        child: Text(choices[1], textAlign: TextAlign.center, style: _label),
      );
}

/// Light pouring from the question card down into the flower, with two loose petals beside it.
class CardFunnel extends StatelessWidget {
  const CardFunnel({super.key, this.height = 96});

  final double height;

  @override
  Widget build(BuildContext context) => IgnorePointer(
        child: ExcludeSemantics(
          child: CustomPaint(
            size: Size(double.infinity, height),
            painter: _FunnelPainter(SaarthiGlass.of(context)),
          ),
        ),
      );
}

class _FunnelPainter extends CustomPainter {
  const _FunnelPainter(this.glass);

  final SaarthiGlass glass;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height, c = w / 2;
    final top = w * 0.4, neck = w * 0.085;
    final funnel = Path()
      ..moveTo(c - top, 0)
      ..cubicTo(c - top * 0.45, h * 0.04, c - neck * 1.5, h * 0.42, c - neck, h)
      ..lineTo(c + neck, h)
      ..cubicTo(c + neck * 1.5, h * 0.42, c + top * 0.45, h * 0.04, c + top, 0)
      ..close();
    canvas.drawPath(
      funnel,
      Paint()
        ..color = glass.glow.withValues(alpha: 0.35)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 12),
    );
    canvas.drawPath(
      funnel,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [glass.sheet.last, glass.glow.withValues(alpha: 0.75), glass.sheet.first],
          stops: const [0, 0.6, 1],
        ).createShader(Offset.zero & size),
    );
    _paintFold(canvas, c, top, neck, h);
    _paintLoosePetal(canvas, Offset(c - w * 0.27, h * 0.66), -0.9, w * 0.11);
    _paintLoosePetal(canvas, Offset(c + w * 0.2, h * 0.98), 0.95, w * 0.09);
  }

  /// The bright fold down the middle.
  void _paintFold(Canvas canvas, double c, double top, double neck, double h) {
    final fold = Path()
      ..moveTo(c - top * 0.42, 0)
      ..cubicTo(c - neck * 1.1, h * 0.1, c - neck * 0.4, h * 0.5, c, h)
      ..cubicTo(c + neck * 0.4, h * 0.5, c + neck * 1.1, h * 0.1, c + top * 0.42, 0)
      ..close();
    canvas.drawPath(
      fold,
      Paint()
        ..color = glass.sheet.first.withValues(alpha: 0.75)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 5),
    );
  }

  void _paintLoosePetal(Canvas canvas, Offset base, double angle, double l) {
    canvas.save();
    canvas.translate(base.dx, base.dy);
    canvas.rotate(angle);
    final petal = Path()
      ..moveTo(0, 0)
      ..cubicTo(-l * 0.08, -l * 0.3, -l * 0.28, -l * 0.5, -l * 0.22, -l * 0.8)
      ..cubicTo(-l * 0.16, -l * 1.04, l * 0.2, -l * 1.04, l * 0.2, -l * 0.74)
      ..cubicTo(l * 0.2, -l * 0.45, l * 0.06, -l * 0.25, 0, 0)
      ..close();
    canvas.drawPath(petal, Paint()..color = glass.glow.withValues(alpha: 0.6));
    canvas.restore();
  }

  @override
  bool shouldRepaint(_FunnelPainter old) => old.glass != glass;
}
