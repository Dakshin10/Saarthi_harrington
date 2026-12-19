import 'package:flutter/material.dart';

/// Rounded line drawings for the two home screen destinations, on a 24 x 24 grid.
enum DestinationDrawing { medicines, family }

class DestinationIcon extends StatelessWidget {
  const DestinationIcon(this.drawing, {super.key, required this.color, required this.size});

  final DestinationDrawing drawing;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) =>
      CustomPaint(size: Size.square(size), painter: _DestinationPainter(drawing, color));
}

class _DestinationPainter extends CustomPainter {
  const _DestinationPainter(this.drawing, this.color);

  final DestinationDrawing drawing;
  final Color color;

  static const double _grid = 24;
  static const double _stroke = 2.2;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / _grid, size.height / _grid);
    final line = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = _stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    switch (drawing) {
      case DestinationDrawing.medicines:
        _bottle(canvas, line);
      case DestinationDrawing.family:
        _people(canvas, line);
    }
  }

  void _bottle(Canvas canvas, Paint line) {
    canvas.drawRRect(RRect.fromLTRBR(6.4, 1.6, 17.6, 5.8, const Radius.circular(1.8)), line);
    final body = Path()
      ..moveTo(8, 5.8)
      ..cubicTo(8, 8, 4, 8, 4, 11.4)
      ..lineTo(4, 19.6)
      ..quadraticBezierTo(4, 22.4, 6.8, 22.4)
      ..lineTo(17.2, 22.4)
      ..quadraticBezierTo(20, 22.4, 20, 19.6)
      ..lineTo(20, 11.4)
      ..cubicTo(20, 8, 16, 8, 16, 5.8);
    canvas
      ..drawPath(body, line)
      ..drawLine(const Offset(12, 12), const Offset(12, 18), line)
      ..drawLine(const Offset(9, 15), const Offset(15, 15), line);
  }

  void _people(Canvas canvas, Paint line) {
    final front = Path()
      ..moveTo(1.4, 21)
      ..cubicTo(1.4, 11.8, 14.4, 11.8, 14.4, 21)
      ..close();
    final back = Path()
      ..moveTo(15.4, 13.7)
      ..cubicTo(19, 12.4, 22.6, 15.4, 22.6, 21)
      ..lineTo(14.4, 21);
    canvas
      ..drawCircle(const Offset(7.9, 7), 3.8, line)
      ..drawPath(front, line)
      ..drawCircle(const Offset(17, 8), 2.8, line)
      ..drawPath(back, line);
  }

  @override
  bool shouldRepaint(_DestinationPainter old) => old.drawing != drawing || old.color != color;
}
