import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

/// Petals of the Saarthi flower. The Android overlay draws the same flower
/// (overlay/FlowerArt.kt): change both together.
const int kBloomPetals = 7;

const _goldenLight = Color(0xFFFFE0A6);
const _golden = Color(0xFFF7B661);
const _terracotta = Color(0xFFE07B3C);
const _shadowTone = Color(0xFF8A3414);
const _auraPeach = Color(0xFFEBA88A);

/// What the flower is doing. One picture per state, the same in the app and over other apps.
enum BloomMood {
  /// Gently floating.
  idle,

  /// Saarthi is talking: a speech-like rhythm. The phone does not report the playback loudness to
  /// Flutter, so the rhythm is not tied to the actual audio.
  speaking,

  /// The microphone is open: a soft halo, and sound waves on both sides that follow the voice.
  listening,

  /// Understanding or planning: rings spread out from the flower.
  thinking,

  /// Waiting for a yes or no: petals open out above the flower.
  asking,

  /// The task is done: the flower settles and two sparkles twinkle.
  done,
}

/// One petal: where it points (degrees clockwise from the top) and its base, middle and tip colours.
typedef _Petal = ({double degrees, List<Color> colors, bool light});

const List<_Petal> _petals = [
  // Back to front, so the light petals overlap the deep ones.
  (degrees: 302, colors: [Color(0xFFF59B35), Color(0xFFFBC777), Color(0xFFFFE0A4)], light: true),
  (degrees: 60, colors: [Color(0xFFD96322), Color(0xFFD57C55), Color(0xFFDC9474)], light: false),
  (degrees: 156, colors: [Color(0xFFDF6A1E), Color(0xFFCB5A2C), Color(0xFFC4623F)], light: false),
  (degrees: 256, colors: [Color(0xFFE67322), Color(0xFFC9562B), Color(0xFFC56A4D)], light: false),
  (degrees: 4, colors: [Color(0xFFF0802A), Color(0xFFDA662F), Color(0xFFD27650)], light: false),
  (degrees: 203, colors: [Color(0xFFF39A45), Color(0xFFF8B57E), Color(0xFFFAC79C)], light: true),
  (degrees: 102, colors: [Color(0xFFF1913A), Color(0xFFF7AC6E), Color(0xFFFAC394)], light: true),
];

/// The animated Saarthi flower. On first build, warm particles gather, the petals form one by one,
/// a glow sweeps across them and the flower settles. Afterwards it follows [mood]. With
/// "Remove animations" on (MediaQuery.disableAnimations) it is drawn complete and still.
///
/// The waves, rings and petals around it are drawn outside [size]: leave about half of [size] free
/// on each side.
class SaarthiBloom extends StatefulWidget {
  const SaarthiBloom({
    super.key,
    this.size = 160,
    this.mood = BloomMood.idle,
    this.assemble = true,
    this.level,
    this.semanticLabel,
  });

  final double size;
  final BloomMood mood;

  /// Play the gather-and-form intro. False draws the finished flower straight away.
  final bool assemble;

  /// Live microphone level, 0..1. Used only while listening.
  final ValueListenable<double>? level;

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
  late final AnimationController _shift =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 420), value: 1);
  late BloomMood _from = widget.mood;
  bool? _still;

  static const _restAfterLoops = 5;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final still = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    if (still == _still) return;
    _still = still;
    if (still) {
      _form.value = 1;
      _shift.value = 1;
      _loop.stop();
      return;
    }
    if (widget.assemble && _form.value == 0) {
      _form.forward();
    } else {
      _form.value = 1;
    }
    _run();
  }

  /// Floats for a while and then rests, so a screen left open does not animate all day. While
  /// Saarthi listens, thinks or speaks it keeps moving.
  void _run() {
    switch (widget.mood) {
      case BloomMood.listening || BloomMood.speaking || BloomMood.thinking:
        _loop.repeat();
      case BloomMood.idle || BloomMood.asking || BloomMood.done:
        _loop.repeat(count: _restAfterLoops);
    }
  }

  @override
  void didUpdateWidget(SaarthiBloom old) {
    super.didUpdateWidget(old);
    if (old.mood == widget.mood) return;
    _from = old.mood;
    if (_still ?? false) {
      _shift.value = 1;
    } else {
      _shift.forward(from: 0);
      _run();
    }
  }

  @override
  void dispose() {
    _form.dispose();
    _loop.dispose();
    _shift.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final still = _still ?? false;
    final level = widget.level;
    final flower = RepaintBoundary(
      child: SizedBox.square(
        dimension: widget.size,
        child: AnimatedBuilder(
          animation: Listenable.merge([_form, _loop, _shift, if (level != null) level]),
          builder: (context, _) => CustomPaint(
            painter: BloomPainter(
              formation: _form.value,
              phase: still ? 0 : _loop.value,
              mood: widget.mood,
              previous: _from,
              shift: _shift.value,
              level: level?.value.clamp(0.0, 1.0) ?? 0.35,
              pixelRatio: MediaQuery.maybeDevicePixelRatioOf(context) ?? 2,
              onDark: Theme.of(context).brightness == Brightness.dark,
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

/// Paints the bloom. [formation] 0..1 runs the intro; [phase] 0..1 is the looping motion;
/// [shift] 0..1 fades from the look of [previous] to that of [mood].
class BloomPainter extends CustomPainter {
  BloomPainter({
    required this.formation,
    required this.phase,
    required this.mood,
    this.previous = BloomMood.idle,
    this.shift = 1,
    this.level = 0.35,
    this.pixelRatio = 2,
    this.sweep,
    this.onDark = false,
  });

  final double formation;
  final double phase;
  final BloomMood mood;
  final BloomMood previous;
  final double shift;
  final double level;
  final double pixelRatio;

  /// Glow position override (0..1 around the flower), used by the splash's light sweep.
  final double? sweep;

  /// Dark background: the white light behind the flower is turned down.
  final bool onDark;

  static const _particles = 22;

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final r = size.shortestSide / 2;
    final t = phase * 2 * math.pi;
    final settled = Curves.easeOut.transform(_seg(formation, 0.75, 1));
    final eased = Curves.easeOutCubic.transform(shift);

    canvas.save();
    canvas.translate(c.dx, c.dy);
    _paintGlow(canvas, r, settled);
    if (eased < 1 && previous != mood) _paintAura(canvas, r, t, previous, (1 - eased) * settled);
    _paintAura(canvas, r, t, mood, (previous == mood ? 1 : eased) * settled);
    _paintParticles(canvas, r);

    final float = math.sin(t) * r * 0.03 * settled;
    canvas.translate(0, mood == BloomMood.listening ? 0 : float);
    canvas.rotate(_turn(mood, t) * settled);
    canvas.scale(_pulse(t));
    final whole = formation >= 1 && sweep == null;
    if (whole) {
      _FlowerSprite.draw(canvas, r, pixelRatio);
    } else {
      final glowAt = sweep ?? _seg(formation, 0.62, 0.95);
      _paintBody(canvas, r, formation: formation, glowAt: glowAt, sweeping: sweep != null);
    }
    canvas.restore();
  }

  static double _turn(BloomMood mood, double t) =>
      mood == BloomMood.thinking ? math.sin(t) * 0.22 : math.sin(t) * 0.035;

  /// How much the whole flower grows with speech, voice or the "done" pop.
  double _pulse(double t) => switch (mood) {
        BloomMood.listening => 1 + 0.03 * math.sin(t * 2) + 0.07 * level,
        BloomMood.speaking => 1 + 0.05 * (math.sin(t * 6).abs() * 0.6 + math.sin(t * 10).abs() * 0.4),
        BloomMood.asking => 1 + 0.025 * math.sin(t * 2),
        BloomMood.done => 0.8 + 0.2 * Curves.easeOutBack.transform(shift),
        BloomMood.idle || BloomMood.thinking => 1,
      };

  /// White light behind the flower and a warm shadow under it.
  void _paintGlow(Canvas canvas, double r, double strength) {
    if (strength == 0) return;
    void glow(Offset at, double radius, Color color, double alpha) => canvas.drawCircle(
          at,
          radius,
          Paint()
            ..shader = RadialGradient(
              colors: [color.withValues(alpha: alpha * strength), color.withValues(alpha: 0)],
            ).createShader(Rect.fromCircle(center: at, radius: radius)),
        );
    glow(Offset(0, r * 0.72), r * 0.95, _terracotta, 0.34);
    glow(Offset(0, -r * 0.2), r * 1.5, const Color(0xFFFFF6EA), onDark ? 0.18 : 0.95);
  }

  void _paintAura(Canvas canvas, double r, double t, BloomMood of, double alpha) {
    if (alpha <= 0) return;
    switch (of) {
      case BloomMood.listening:
        _paintHalo(canvas, r, alpha);
        _paintWaves(canvas, r, t, alpha, level);
      case BloomMood.speaking:
        _paintHalo(canvas, r, alpha);
        _paintWaves(canvas, r, t, alpha * 0.7, 0.35);
      case BloomMood.thinking:
        _paintRings(canvas, r, alpha);
      case BloomMood.asking:
        _paintBurst(canvas, r, t, alpha);
      case BloomMood.done:
        _paintSparkles(canvas, r, t, alpha);
      case BloomMood.idle:
        break;
    }
  }

  void _ring(Canvas canvas, double radius, double alpha, double width) {
    canvas.drawCircle(
      Offset.zero,
      radius + width,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = width * 2
        ..color = _auraPeach.withValues(alpha: 0.16 * alpha),
    );
    canvas.drawCircle(
      Offset.zero,
      radius,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = width
        ..color = Colors.white.withValues(alpha: 0.9 * alpha),
    );
  }

  void _paintHalo(Canvas canvas, double r, double alpha) {
    _ring(canvas, r * 1.32, alpha, r * 0.022);
    _ring(canvas, r * 1.62, alpha * 0.6, r * 0.016);
  }

  /// Crescents on both sides. They move outwards and grow with the voice.
  void _paintWaves(Canvas canvas, double r, double t, double alpha, double loud) {
    for (var i = 0; i < 3; i++) {
      final wave = 0.5 + 0.5 * math.sin(t * 2 - i * 1.1);
      final x = r * (1.72 + 0.3 * i + 0.06 * wave + 0.1 * loud);
      final half = r * (0.62 - 0.14 * i) * (0.85 + 0.3 * loud);
      final thick = r * (0.13 - 0.03 * i);
      final paint = Paint()
        ..color = (i == 1 ? Colors.white : _auraPeach)
            .withValues(alpha: alpha * (0.75 - 0.18 * i) * (0.45 + 0.55 * wave));
      for (final side in const [-1.0, 1.0]) {
        canvas.drawPath(
          Path()
            ..moveTo(side * (x - half * 0.42), -half)
            ..quadraticBezierTo(side * (x + thick + half * 0.16), 0, side * (x - half * 0.42), half)
            ..quadraticBezierTo(side * (x - thick + half * 0.16), 0, side * (x - half * 0.42), -half),
          paint,
        );
      }
    }
  }

  void _paintRings(Canvas canvas, double r, double alpha) {
    for (var i = 0; i < 3; i++) {
      final p = (phase * 2 + i / 3) % 1.0;
      final fade = math.sin(p * math.pi);
      _ring(canvas, r * (1.08 + 0.8 * p), alpha * fade, r * 0.02);
    }
  }

  static const _burst = [(-80.0, 0.34), (-52.0, 0.56), (-19.0, 0.64), (19.0, 0.64), (50.0, 0.54), (79.0, 0.32)];

  /// Petals opening out above the flower.
  void _paintBurst(Canvas canvas, double r, double t, double alpha) {
    for (var i = 0; i < _burst.length; i++) {
      final (degrees, length) = _burst[i];
      final wave = 0.5 + 0.5 * math.sin(t * 2 + i * 1.3);
      final from = r * (1.12 + 0.14 * wave) * (0.8 + 0.2 * shift);
      final len = r * length;
      canvas.save();
      canvas.rotate(degrees * math.pi / 180);
      canvas.translate(0, -from);
      canvas.drawPath(
        petalPath(len, len * 0.46),
        Paint()
          ..shader = LinearGradient(
            begin: Alignment.bottomCenter,
            end: Alignment.topCenter,
            colors: [
              const Color(0xFFFFE3C4).withValues(alpha: 0.7 * alpha),
              const Color(0xFFF5A676).withValues(alpha: (0.7 + 0.3 * wave) * alpha),
            ],
          ).createShader(Rect.fromLTWH(-len / 2, -len, len, len)),
      );
      canvas.restore();
    }
  }

  void _paintSparkles(Canvas canvas, double r, double t, double alpha) {
    const spots = [(1.06, -0.82, 0.24), (-1.02, 0.72, 0.2), (1.2, 0.42, 0.12)];
    for (var i = 0; i < spots.length; i++) {
      final (x, y, s) = spots[i];
      final twinkle = 0.7 + 0.3 * math.sin(t * 3 + i * 2);
      canvas.drawPath(
        sparklePath(Offset(x * r, y * r), s * r * twinkle),
        Paint()..color = const Color(0xFFF5B27A).withValues(alpha: alpha * twinkle),
      );
    }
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

  /// Progress of [v] through the window [a]..[b], as 0..1.
  static double _seg(double v, double a, double b) => ((v - a) / (b - a)).clamp(0.0, 1.0);

  @override
  bool shouldRepaint(BloomPainter old) =>
      old.formation != formation ||
      old.phase != phase ||
      old.mood != mood ||
      old.shift != shift ||
      old.level != level ||
      old.sweep != sweep;
}

/// A petal with its narrow end at the origin and its round tip at (0, -[length]).
Path petalPath(double length, double width) {
  final l = length, w = width;
  return Path()
    ..moveTo(0, 0)
    ..cubicTo(-w * 0.16, -l * 0.2, -w * 0.5, -l * 0.4, -w * 0.5, -l * 0.67)
    ..cubicTo(-w * 0.5, -l * 0.89, -w * 0.27, -l, 0, -l)
    ..cubicTo(w * 0.27, -l, w * 0.5, -l * 0.89, w * 0.5, -l * 0.67)
    ..cubicTo(w * 0.5, -l * 0.4, w * 0.16, -l * 0.2, 0, 0)
    ..close();
}

/// A four-pointed star.
Path sparklePath(Offset c, double s) => Path()
  ..moveTo(c.dx, c.dy - s)
  ..quadraticBezierTo(c.dx + s * 0.14, c.dy - s * 0.14, c.dx + s, c.dy)
  ..quadraticBezierTo(c.dx + s * 0.14, c.dy + s * 0.14, c.dx, c.dy + s)
  ..quadraticBezierTo(c.dx - s * 0.14, c.dy + s * 0.14, c.dx - s, c.dy)
  ..quadraticBezierTo(c.dx - s * 0.14, c.dy - s * 0.14, c.dx, c.dy - s)
  ..close();

/// Petals and centre around the origin, inside radius [r].
void _paintBody(Canvas canvas, double r, {double formation = 1, double glowAt = 1, bool sweeping = false}) {
  for (var i = 0; i < _petals.length; i++) {
    // Each petal forms in turn, with a small overshoot.
    final start = 0.3 + i * 0.05;
    final grow = Curves.easeOutBack.transform(BloomPainter._seg(formation, start, start + 0.22));
    if (grow <= 0) continue;
    final petal = _petals[i];
    canvas.save();
    canvas.rotate(petal.degrees * math.pi / 180);
    canvas.scale(grow);
    _paintPetal(canvas, r, petal);
    if (sweeping || (glowAt > 0 && glowAt < 1)) {
      var d = (petal.degrees / 360 - glowAt).abs();
      d = math.min(d, 1 - d);
      final glow = math.exp(-d * d / 0.012);
      if (glow > 0.01) {
        canvas.drawPath(
          petalPath(r * 0.98, r * 0.62),
          Paint()
            ..color = _goldenLight.withValues(alpha: 0.55 * glow)
            ..blendMode = BlendMode.screen,
        );
      }
    }
    canvas.restore();
  }
  _paintCentre(canvas, r, Curves.easeOutBack.transform(BloomPainter._seg(formation, 0.55, 0.8)));
}

void _paintPetal(Canvas canvas, double r, _Petal petal) {
  final len = r * 0.98, wid = r * 0.62;
  final path = petalPath(len, wid);
  final box = Rect.fromLTWH(-wid / 2, -len, wid, len);
  canvas.drawPath(
    path.shift(Offset(r * 0.015, r * 0.03)),
    Paint()
      ..color = _shadowTone.withValues(alpha: 0.35)
      ..maskFilter = MaskFilter.blur(BlurStyle.normal, r * 0.045),
  );
  canvas.drawPath(
    path,
    Paint()
      ..shader = LinearGradient(
        begin: Alignment.bottomCenter,
        end: Alignment.topCenter,
        colors: petal.colors,
        stops: const [0.05, 0.55, 1],
      ).createShader(box),
  );
  canvas.save();
  canvas.clipPath(path);
  // Round volume: a darker far edge and a soft light near the tip.
  canvas.drawPath(
    path.shift(Offset(-wid * 0.05, -len * 0.02)),
    Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = r * 0.11
      ..color = _shadowTone.withValues(alpha: petal.light ? 0.14 : 0.26)
      ..maskFilter = MaskFilter.blur(BlurStyle.normal, r * 0.05),
  );
  canvas.drawOval(
    Rect.fromCenter(center: Offset(-wid * 0.08, -len * 0.74), width: wid * 0.5, height: len * 0.34),
    Paint()
      ..color = Colors.white.withValues(alpha: petal.light ? 0.3 : 0.16)
      ..maskFilter = MaskFilter.blur(BlurStyle.normal, r * 0.07),
  );
  canvas.restore();
  // Light caught on the edge.
  canvas.drawPath(
    path,
    Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = r * 0.016
      ..shader = LinearGradient(
        begin: Alignment.bottomCenter,
        end: Alignment.topCenter,
        colors: [
          _goldenLight.withValues(alpha: 0.95),
          _goldenLight.withValues(alpha: petal.light ? 0.55 : 0.1),
          _goldenLight.withValues(alpha: 0),
        ],
        stops: const [0, 0.5, 0.95],
      ).createShader(box),
  );
}

void _paintCentre(Canvas canvas, double r, double scale) {
  if (scale <= 0) return;
  final cr = r * 0.185 * scale;
  canvas.drawCircle(
    Offset(0, r * 0.02),
    cr * 1.08,
    Paint()
      ..color = _shadowTone.withValues(alpha: 0.4)
      ..maskFilter = MaskFilter.blur(BlurStyle.normal, r * 0.035),
  );
  canvas.drawCircle(
    Offset.zero,
    cr,
    Paint()
      ..shader = const RadialGradient(
        center: Alignment(-0.25, -0.45),
        radius: 0.95,
        colors: [Color(0xFFF9B878), Color(0xFFE98A45), Color(0xFFD86A22)],
      ).createShader(Rect.fromCircle(center: Offset.zero, radius: cr)),
  );
}

/// The finished flower, drawn once per size and then reused: its soft shadows are too slow to
/// paint again on every frame.
class _FlowerSprite {
  static const _margin = 1.2;
  static const _maxSizes = 6;
  static final Map<int, ui.Image> _cache = {};

  static void draw(Canvas canvas, double r, double pixelRatio) {
    final px = (r * 2 * _margin * pixelRatio).ceil().clamp(1, 1400);
    final image = _cache[px] ??= _render(px);
    final half = r * _margin;
    canvas.drawImageRect(
      image,
      Rect.fromLTWH(0, 0, image.width.toDouble(), image.height.toDouble()),
      Rect.fromLTRB(-half, -half, half, half),
      Paint()..filterQuality = FilterQuality.medium,
    );
  }

  static ui.Image _render(int px) {
    if (_cache.length >= _maxSizes) _cache.remove(_cache.keys.first);
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder)..translate(px / 2, px / 2);
    _paintBody(canvas, px / 2 / _margin);
    final picture = recorder.endRecording();
    final image = picture.toImageSync(px, px);
    picture.dispose();
    return image;
  }
}

/// The small, still flower used as the app's mark.
class SaarthiFlower extends StatelessWidget {
  const SaarthiFlower({super.key, this.size = 40});

  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: SizedBox.square(
          dimension: size,
          child: CustomPaint(painter: _MarkPainter(MediaQuery.maybeDevicePixelRatioOf(context) ?? 2)),
        ),
      );
}

class _MarkPainter extends CustomPainter {
  const _MarkPainter(this.pixelRatio);

  final double pixelRatio;

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    canvas.translate(c.dx, c.dy);
    _FlowerSprite.draw(canvas, size.shortestSide / 2, pixelRatio);
  }

  @override
  bool shouldRepaint(_MarkPainter old) => old.pixelRatio != pixelRatio;
}
