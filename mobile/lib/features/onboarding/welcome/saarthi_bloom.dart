import 'dart:math' as math;

import 'package:flutter/material.dart';

/// Petal count of the welcome bloom (the brand brief's six-petal flower). The small in-app
/// SaarthiFlower mark in saarthi_ui.dart still draws eight petals.
const int kBloomPetals = 6;

const _terracotta = Color(0xFFE07B3C);
const _terracottaDeep = Color(0xFFB8572A);
const _golden = Color(0xFFF7B661);
const _goldenLight = Color(0xFFFFD98E);

/// What the flower is doing.
enum BloomMood {
  /// Gently floating.
  idle,

  /// Saarthi is talking: petals pulse in a speech-like rhythm. The phone does not report the
  /// playback loudness to Flutter, so the rhythm is not tied to the actual audio.
  speaking,

  /// The microphone is open: a slow breath and a soft halo.
  listening,
}

/// The animated Saarthi flower. On first build, warm particles gather, the petals form one by one,
/// a glow sweeps across them and the flower settles. Afterwards it follows [mood]. With
/// "Remove animations" on (MediaQuery.disableAnimations) it is drawn complete and still.
class SaarthiBloom extends StatefulWidget {
  const SaarthiBloom({
    super.key,
    this.size = 160,
    this.mood = BloomMood.idle,
    this.assemble = true,
    this.semanticLabel,
  });

  final double size;
  final BloomMood mood;

  /// Play the gather-and-form intro. False draws the finished flower straight away.
  final bool assemble;

  /// Read by screen readers, e.g. "Saarthi is listening". Null hides the flower from them.
  final String? semanticLabel;

  /// How long the gather-and-form intro takes.
  static const assembleDuration = Duration(milliseconds: 2400);

  @override
  State<SaarthiBloom> createState() => _SaarthiBloomState();
}

class _SaarthiBloomState extends State<SaarthiBloom> with TickerProviderStateMixin {
  late final AnimationController _form = AnimationController(vsync: this, duration: SaarthiBloom.assembleDuration);
  late final AnimationController _loop = AnimationController(vsync: this, duration: const Duration(milliseconds: 4200));
  bool? _still;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final still = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    if (still == _still) return;
    _still = still;
    if (still) {
      _form.value = 1;
      _loop.stop();
      return;
    }
    if (widget.assemble && _form.value == 0) {
      _form.forward();
    } else {
      _form.value = 1;
    }
    _loop.repeat();
  }

  @override
  void dispose() {
    _form.dispose();
    _loop.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final still = _still ?? false;
    final flower = RepaintBoundary(
      child: SizedBox.square(
        dimension: widget.size,
        child: AnimatedBuilder(
          animation: Listenable.merge([_form, _loop]),
          builder: (context, _) => CustomPaint(
            painter: BloomPainter(
              formation: _form.value,
              phase: still ? 0 : _loop.value,
              mood: still ? BloomMood.idle : widget.mood,
            ),
          ),
        ),
      ),
    );
    final label = widget.semanticLabel;
    if (label == null) return ExcludeSemantics(child: flower);
    return Semantics(label: label, liveRegion: true, child: ExcludeSemantics(child: flower));
  }
}

/// Paints the bloom. [formation] 0..1 runs the intro; [phase] 0..1 is the looping motion.
class BloomPainter extends CustomPainter {
  BloomPainter({required this.formation, required this.phase, required this.mood, this.sweep});

  final double formation;
  final double phase;
  final BloomMood mood;

  /// Glow position override (0..1 around the flower), used by the splash's light sweep.
  final double? sweep;

  static const _particles = 22;

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final r = size.shortestSide / 2;
    final t = phase * 2 * math.pi;

    // Floating: a few pixels up and down and a breath of rotation, once the flower has formed.
    final settled = Curves.easeOut.transform(_seg(formation, 0.75, 1));
    final listening = mood == BloomMood.listening;
    final float = listening ? 0.0 : math.sin(t) * r * 0.03 * settled;
    final breathe = listening ? 1 + 0.045 * math.sin(t) : 1.0;

    canvas.save();
    canvas.translate(c.dx, c.dy + float);
    canvas.scale(breathe);
    canvas.rotate(math.sin(t) * 0.02 * settled);

    _paintHalo(canvas, r, t);
    _paintParticles(canvas, r);
    _paintShadow(canvas, r);
    final glowAt = sweep ?? _seg(formation, 0.62, 0.95);
    for (var i = 0; i < kBloomPetals; i++) {
      _paintPetal(canvas, r, i, t, glowAt);
    }
    _paintCentre(canvas, r);
    canvas.restore();
  }

  void _paintHalo(Canvas canvas, double r, double t) {
    final base = Curves.easeOut.transform(_seg(formation, 0.5, 1));
    if (base == 0) return;
    final listening = mood == BloomMood.listening;
    final pulse = listening ? 0.5 + 0.5 * math.sin(t) : 0.0;
    final haloR = r * (listening ? 0.98 + 0.06 * pulse : 0.92);
    canvas.drawCircle(
      Offset.zero,
      haloR,
      Paint()
        ..shader = RadialGradient(colors: [
          _goldenLight.withValues(alpha: 0.38 * base),
          _golden.withValues(alpha: (listening ? 0.16 + 0.1 * pulse : 0.1) * base),
          _golden.withValues(alpha: 0),
        ], stops: const [0.25, 0.7, 1]).createShader(Rect.fromCircle(center: Offset.zero, radius: haloR)),
    );
  }

  /// Warm sparks drift in from a ring and fade as the petals take shape.
  void _paintParticles(Canvas canvas, double r) {
    final fade = 1 - _seg(formation, 0.35, 0.6);
    if (fade <= 0) return;
    final move = Curves.easeInOutCubic.transform(_seg(formation, 0, 0.45));
    for (var i = 0; i < _particles; i++) {
      final seed = (i * 97 % 360) * math.pi / 180;
      final start = r * (0.95 + (i % 4) * 0.08);
      final dist = start * (1 - move) + r * 0.12 * move;
      final angle = seed + move * 1.4;
      final p = Offset(math.cos(angle) * dist, math.sin(angle) * dist);
      final dot = r * (0.025 + (i % 3) * 0.008);
      final colour = i.isEven ? _terracotta : _golden;
      canvas.drawCircle(
        p,
        dot * 2.2,
        Paint()
          ..color = colour.withValues(alpha: 0.18 * fade)
          ..maskFilter = MaskFilter.blur(BlurStyle.normal, dot),
      );
      canvas.drawCircle(p, dot, Paint()..color = colour.withValues(alpha: 0.85 * fade));
    }
  }

  void _paintShadow(Canvas canvas, double r) {
    final s = _seg(formation, 0.4, 0.9);
    if (s == 0) return;
    canvas.drawOval(
      Rect.fromCenter(center: Offset(0, r * 0.1), width: r * 1.5, height: r * 1.5),
      Paint()
        ..color = _terracottaDeep.withValues(alpha: 0.12 * s)
        ..maskFilter = MaskFilter.blur(BlurStyle.normal, r * 0.14),
    );
  }

  void _paintPetal(Canvas canvas, double r, int i, double t, double glowAt) {
    // Each petal forms in turn, with a small overshoot.
    final start = 0.3 + i * 0.06;
    final grow = Curves.easeOutBack.transform(_seg(formation, start, start + 0.22));
    if (grow <= 0) return;
    var scale = grow;
    if (mood == BloomMood.speaking) {
      // Speech-like rhythm: two mixed waves, offset per petal.
      final wave = math.sin(t * 6 + i * 0.9).abs() * 0.6 + math.sin(t * 9.5 + i * 1.7).abs() * 0.4;
      scale *= 1 + 0.07 * wave;
    }
    final deep = i.isEven;
    final len = r * 0.86;
    final wid = r * 0.52;
    final rect = Rect.fromCenter(center: Offset(0, -len * 0.52), width: wid, height: len);

    canvas.save();
    canvas.rotate(i * 2 * math.pi / kBloomPetals);
    canvas.scale(scale);

    final petalPath = Path()..addOval(rect);
    // Body: deeper at the base, lighter at the tip, for depth.
    canvas.drawPath(
      petalPath,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.bottomCenter,
          end: Alignment.topCenter,
          colors: deep
              ? const [_terracottaDeep, _terracotta, Color(0xFFEE9A5E)]
              : const [_terracotta, _golden, _goldenLight],
          stops: const [0, 0.55, 1],
        ).createShader(rect),
    );
    // Soft highlight down one side.
    canvas.drawOval(
      Rect.fromCenter(center: Offset(-wid * 0.14, -len * 0.6), width: wid * 0.28, height: len * 0.55),
      Paint()
        ..color = Colors.white.withValues(alpha: 0.22)
        ..maskFilter = MaskFilter.blur(BlurStyle.normal, wid * 0.08),
    );
    // The travelling glow: brightest on the petal nearest the sweep. Off once the intro is done.
    final sweeping = sweep != null || (glowAt > 0 && glowAt < 1);
    if (sweeping) {
      var d = (i / kBloomPetals - glowAt).abs();
      d = math.min(d, 1 - d);
      final glow = math.exp(-d * d / 0.012);
      if (glow > 0.01) {
        canvas.drawPath(
          petalPath,
          Paint()
            ..color = _goldenLight.withValues(alpha: 0.55 * glow)
            ..blendMode = BlendMode.screen,
        );
      }
    }
    // Fine edge for definition.
    canvas.drawPath(
      petalPath,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = r * 0.012
        ..color = _terracottaDeep.withValues(alpha: 0.25),
    );
    canvas.restore();
  }

  void _paintCentre(Canvas canvas, double r) {
    final s = Curves.easeOutBack.transform(_seg(formation, 0.55, 0.8));
    if (s <= 0) return;
    final cr = r * 0.16 * s;
    canvas.drawCircle(
      Offset.zero,
      cr,
      Paint()
        ..shader = const RadialGradient(
          center: Alignment(-0.3, -0.3),
          colors: [Color(0xFFFFF1CC), _golden, _terracotta],
        ).createShader(Rect.fromCircle(center: Offset.zero, radius: cr)),
    );
  }

  /// Progress of [v] through the window [a]..[b], as 0..1.
  static double _seg(double v, double a, double b) => ((v - a) / (b - a)).clamp(0.0, 1.0);

  @override
  bool shouldRepaint(BloomPainter old) =>
      old.formation != formation || old.phase != phase || old.mood != mood || old.sweep != sweep;
}
