import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../../core/design_tokens.dart';
import '../../../core/saarthi_ui.dart';
import 'saarthi_bloom.dart';

/// The product introduction shown once, after setup: the flower glides down from the top, grows
/// with a slight 3D tilt, a warm light sweeps across its petals, the wordmark appears, and the
/// screen moves on to Home by itself. With animations turned off it shows the finished frame
/// briefly instead.
class IntroSplash extends StatefulWidget {
  const IntroSplash({super.key, required this.onDone});

  final VoidCallback onDone;

  static const duration = Duration(milliseconds: 3600);
  static const stillDuration = Duration(milliseconds: 900);

  @override
  State<IntroSplash> createState() => _IntroSplashState();
}

class _IntroSplashState extends State<IntroSplash> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: IntroSplash.duration);
  bool _started = false;
  bool _done = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    _still = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    // With animations off the controller only times how long the finished frame is held.
    if (_still) _c.duration = IntroSplash.stillDuration;
    _c.forward().whenComplete(_finish);
  }

  bool _still = false;

  void _finish() {
    if (_done || !mounted) return;
    _done = true;
    widget.onDone();
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  static double _seg(double v, double a, double b) => ((v - a) / (b - a)).clamp(0.0, 1.0);

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final size = MediaQuery.sizeOf(context);
    final flower = math.min(size.width, size.height) * 0.42;
    return Scaffold(
      backgroundColor: p.bg,
      body: Semantics(
        label: 'Saarthi',
        child: ExcludeSemantics(
          child: AnimatedBuilder(
            animation: _c,
            builder: (context, _) {
              final v = _still ? 1.0 : _c.value;
              // 0.00-0.40: glide from above the screen to the centre.
              final travel = Curves.easeOutCubic.transform(_seg(v, 0, 0.4));
              final y = -size.height * 0.45 * (1 - travel);
              // 0.15-0.55: grow, with a forward tilt that flattens as it lands (the 3D feel).
              final grow = Curves.easeOutBack.transform(_seg(v, 0.15, 0.55));
              final scale = 0.45 + 0.6 * grow;
              final tilt = (1 - Curves.easeOut.transform(_seg(v, 0.1, 0.6))) * 0.9;
              // 0.45-0.80: the light sweep travels once around the petals.
              final sweepT = _seg(v, 0.45, 0.8);
              final sweep = sweepT > 0 && sweepT < 1 ? sweepT : null;
              // 0.60-0.85: the wordmark rises in.
              final word = Curves.easeOutCubic.transform(_seg(v, 0.6, 0.85));
              // 0.85-1.00: settle to rest.
              final settle = 1 + 0.03 * math.sin(_seg(v, 0.85, 1) * math.pi);
              return Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Transform.translate(
                      offset: Offset(0, y),
                      child: Transform(
                        alignment: Alignment.center,
                        transform: Matrix4.identity()
                          ..setEntry(3, 2, 0.0012)
                          ..rotateX(tilt)
                          ..scaleByDouble(scale * settle, scale * settle, 1, 1),
                        child: Opacity(
                          opacity: _seg(v, 0, 0.12),
                          child: SizedBox.square(
                            dimension: flower,
                            child: CustomPaint(
                              painter: BloomPainter(formation: 1, phase: 0, mood: BloomMood.idle, sweep: sweep),
                            ),
                          ),
                        ),
                      ),
                    ),
                    SizedBox(height: SaarthiSpace.xl * word),
                    Opacity(
                      opacity: word,
                      child: Transform.translate(
                        offset: Offset(0, 18 * (1 - word)),
                        child: Text(
                          'Saarthi',
                          style: TextStyle(
                            fontFamily: kSerifFamily,
                            fontFamilyFallback: kSerifFallback,
                            fontSize: 52,
                            fontWeight: FontWeight.w700,
                            color: p.ink,
                            letterSpacing: 0.5,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}
