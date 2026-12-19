import 'dart:math' as math;

import 'package:flutter/material.dart';

const _petalDeep = Color(0xFFE07B3C);
const _petalLight = Color(0xFFF7B661);
const _ground = Color(0xFFD9DE9A);

/// The flat eight-petal flower beside the name on the home screen.
class HomeFlower extends StatelessWidget {
  const HomeFlower({super.key, this.size = 40});

  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: SizedBox.square(dimension: size, child: CustomPaint(painter: _FlowerPainter())),
      );
}

class _FlowerPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final r = size.shortestSide / 2;
    // Light petals first, deep petals on top, so they read as eight distinct petals.
    for (final i in [1, 3, 5, 7, 0, 2, 4, 6]) {
      final paint = Paint()..color = i.isEven ? _petalDeep : _petalLight;
      canvas.save();
      canvas.translate(c.dx, c.dy);
      canvas.rotate(i * math.pi / 4);
      canvas.drawOval(Rect.fromCenter(center: Offset(0, -r * 0.52), width: r * 0.42, height: r * 0.84), paint);
      canvas.restore();
    }
    canvas.drawCircle(c, r * 0.12, Paint()..color = _petalLight);
  }

  @override
  bool shouldRepaint(_FlowerPainter oldDelegate) => false;
}

/// Soft hills, a tree and a small house: the foot of the home screen. Its ground colour
/// runs on under the system navigation bar.
class LandscapeFooter extends StatelessWidget {
  const LandscapeFooter({super.key, required this.height});

  final double height;

  @override
  Widget build(BuildContext context) => IgnorePointer(
        child: ExcludeSemantics(
          child: Column(
            children: [
              SizedBox(height: height, width: double.infinity, child: CustomPaint(painter: _LandscapePainter())),
              Container(height: MediaQuery.viewPaddingOf(context).bottom, color: _ground),
            ],
          ),
        ),
      );
}

class _LandscapePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    Path hill(double y0, double cx1, double cy1, double mx, double my, double cx2, double cy2, double y1) => Path()
      ..moveTo(0, h * y0)
      ..quadraticBezierTo(w * cx1, h * cy1, w * mx, h * my)
      ..quadraticBezierTo(w * cx2, h * cy2, w, h * y1)
      ..lineTo(w, h)
      ..lineTo(0, h)
      ..close();
    canvas.drawPath(hill(0.45, 0.2, 0.2, 0.45, 0.42, 0.7, 0.15, 0.35), Paint()..color = const Color(0xFFF8E3CC));
    canvas.drawPath(hill(0.7, 0.3, 0.5, 0.6, 0.68, 0.85, 0.55, 0.62), Paint()..color = const Color(0xFFF3D2B0));
    canvas.drawPath(hill(0.86, 0.25, 0.8, 0.5, 0.82, 0.75, 0.84, 0.86), Paint()..color = _ground);

    final bush = Paint()..color = const Color(0xFFB9C97A);
    for (final b in [Offset(w * 0.55, h * 0.88), Offset(w * 0.62, h * 0.86), Offset(w * 0.93, h * 0.88)]) {
      canvas.drawCircle(b, h * 0.09, bush);
    }

    // Tree on the left.
    final tx = w * 0.16;
    canvas.drawLine(
      Offset(tx, h * 0.9),
      Offset(tx, h * 0.55),
      Paint()
        ..color = const Color(0xFFA9774F)
        ..strokeWidth = 4
        ..strokeCap = StrokeCap.round,
    );
    final crown = Paint()..color = const Color(0xFFA8BD68);
    canvas.drawCircle(Offset(tx, h * 0.45), h * 0.17, crown);
    canvas.drawCircle(Offset(tx - h * 0.13, h * 0.55), h * 0.12, crown);
    canvas.drawCircle(Offset(tx + h * 0.13, h * 0.55), h * 0.12, crown);

    // House on the right.
    final hx = w * 0.72, hy = h * 0.5, hw = w * 0.17, hh = h * 0.36;
    canvas.drawRect(Rect.fromLTWH(hx, hy, hw, hh), Paint()..color = const Color(0xFFFFF7EE));
    final roof = Path()
      ..moveTo(hx - hw * 0.12, hy + 2)
      ..lineTo(hx + hw * 0.2, hy - hh * 0.5)
      ..lineTo(hx + hw * 0.95, hy - hh * 0.5)
      ..lineTo(hx + hw * 1.12, hy + 2)
      ..close();
    canvas.drawPath(roof, Paint()..color = const Color(0xFFD4774A));
    canvas.drawRect(
        Rect.fromLTWH(hx + hw * 0.72, hy - hh * 0.72, hw * 0.1, hh * 0.3), Paint()..color = const Color(0xFFB65E37));
    final window = Paint()..color = const Color(0xFFB07A55);
    canvas.drawRect(Rect.fromLTWH(hx + hw * 0.15, hy + hh * 0.3, hw * 0.18, hh * 0.25), window);
    canvas.drawRect(Rect.fromLTWH(hx + hw * 0.62, hy + hh * 0.3, hw * 0.18, hh * 0.25), window);
  }

  @override
  bool shouldRepaint(_LandscapePainter oldDelegate) => false;
}
