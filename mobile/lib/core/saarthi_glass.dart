import 'dart:math' as math;

import 'package:flutter/material.dart';

import 'design_tokens.dart';

/// The soft, glowing surfaces every Saarthi screen is built from. The Android overlay uses the same
/// values (overlay/GlassSurfaces.kt): change both together.
@immutable
class SaarthiGlass {
  const SaarthiGlass({
    required this.backdrop,
    required this.blush,
    required this.pane,
    required this.bubble,
    required this.sheet,
    required this.button,
    required this.rim,
    required this.shadow,
    required this.glow,
    required this.frost,
    required this.peach,
    required this.sage,
  });

  /// Page background, top to bottom, and the warm light laid over it.
  final List<Color> backdrop;
  final Color blush;

  /// Cards and pills, the user's own words, and the raised "Send this message?" card.
  final List<Color> pane, bubble, sheet;

  /// Main button, top to bottom. White text on it is at least 4.5:1.
  final List<Color> button;

  /// Light edge of every surface.
  final Color rim;

  /// Soft shadow, and the orange light around a raised card.
  final Color shadow, glow;

  /// Frosted glass: a see-through, lighter pane, top-left to bottom-right. The page shows through.
  final List<Color> frost;

  /// Muted peach panel inside a card (the "Action Mode" panel), and the sage tint of "Ready".
  final List<Color> peach, sage;

  static const light = SaarthiGlass(
    backdrop: [Color(0xFFFBF4EE), Color(0xFFF8ECE5), Color(0xFFFAF2EB)],
    blush: Color(0xFFF9DDD0),
    pane: [Color(0xFFFEF8F4), Color(0xFFFBF0EA)],
    bubble: [Color(0xFFFDF2F2), Color(0xFFFCF3F0)],
    sheet: [Color(0xFFFEF6F0), Color(0xFFFFF0E2), Color(0xFFFDEBD8)],
    button: [Color(0xFFBE572E), Color(0xFFA8461F)],
    rim: Color(0xE6FFFFFF),
    shadow: Color(0xFFB4664A),
    glow: Color(0xFFFFB27A),
    frost: [Color(0xC7FFFFFF), Color(0x8CFFF6F0)],
    peach: [Color(0xFFFCE6D8), Color(0xFFFBEDE3)],
    sage: [Color(0xE6F3F5E8), Color(0xCCEAEFDC)],
  );

  static const dark = SaarthiGlass(
    backdrop: [Color(0xFF1E1611), Color(0xFF231912), Color(0xFF1E1611)],
    blush: Color(0xFF3A2416),
    pane: [Color(0xFF2E231C), Color(0xFF2A201A)],
    bubble: [Color(0xFF34261F), Color(0xFF30231D)],
    sheet: [Color(0xFF35271D), Color(0xFF33271F), Color(0xFF3A2A1E)],
    button: [Color(0xFFF3BB88), Color(0xFFF0B27A)],
    rim: Color(0x33FFE3C8),
    shadow: Color(0xFF000000),
    glow: Color(0xFFB4622E),
    frost: [Color(0xD9352820), Color(0xBF2A201A)],
    peach: [Color(0xFF3D2A1F), Color(0xFF36261C)],
    sage: [Color(0xE6243A2A), Color(0xCC1F3426)],
  );

  static SaarthiGlass of(BuildContext context) => Theme.of(context).brightness == Brightness.dark ? dark : light;
  static SaarthiGlass forPalette(SaarthiPalette p) => identical(p, SaarthiPalette.dark) ? dark : light;

  LinearGradient get buttonGradient => _down(button);

  static LinearGradient _down(List<Color> colors) =>
      LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: colors);

  /// A card or pill: light edge, barely-there gradient, soft shadow.
  BoxDecoration paneBox({double radius = SaarthiRadius.card, List<Color>? colors, Color? edge}) => BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: colors ?? pane,
        ),
        borderRadius: BorderRadius.circular(radius),
        border: Border.all(color: edge ?? rim, width: 1.4),
        boxShadow: [BoxShadow(color: shadow.withValues(alpha: 0.13), blurRadius: 22, offset: const Offset(0, 8))],
      );

  /// Frosted glass: a see-through light pane with a bright rim and a soft, wide shadow. Used by the
  /// home and conversation screens for chips, cards, the type box and round buttons.
  BoxDecoration frostBox({double radius = SaarthiRadius.card, List<Color>? colors, Color? edge, double lift = 1}) =>
      BoxDecoration(
        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: colors ?? frost),
        borderRadius: BorderRadius.circular(radius),
        border: Border.all(color: edge ?? rim, width: 1.2),
        boxShadow: [
          BoxShadow(color: shadow.withValues(alpha: 0.10 * lift), blurRadius: 26, offset: const Offset(0, 10)),
        ],
      );

  /// The raised card that asks for an answer: warm gradient with light spilling out around it.
  BoxDecoration sheetBox({double radius = 36}) => BoxDecoration(
        gradient: _down(sheet),
        borderRadius: BorderRadius.circular(radius),
        border: Border.all(color: rim, width: 2),
        boxShadow: [
          BoxShadow(color: glow.withValues(alpha: 0.55), blurRadius: 34, spreadRadius: 1),
          BoxShadow(color: shadow.withValues(alpha: 0.16), blurRadius: 26, offset: const Offset(0, 14)),
        ],
      );
}

/// A [Scaffold] on the warm page background. Every screen uses it, so they all share one look.
class SaarthiScaffold extends StatelessWidget {
  const SaarthiScaffold({
    super.key,
    this.appBar,
    required this.body,
    this.floatingActionButton,
    this.resizeToAvoidBottomInset,
  });

  final PreferredSizeWidget? appBar;
  final Widget body;
  final Widget? floatingActionButton;
  final bool? resizeToAvoidBottomInset;

  @override
  Widget build(BuildContext context) => CustomPaint(
        painter: _BackdropPainter(SaarthiGlass.of(context)),
        child: Scaffold(
          backgroundColor: Colors.transparent,
          appBar: appBar,
          body: body,
          floatingActionButton: floatingActionButton,
          resizeToAvoidBottomInset: resizeToAvoidBottomInset,
        ),
      );
}

/// A frosted-glass surface ([SaarthiGlass.frostBox]) that can be tapped. Ink stays inside the shape.
class GlassPanel extends StatelessWidget {
  const GlassPanel({
    super.key,
    required this.child,
    this.radius = SaarthiRadius.card,
    this.padding = EdgeInsets.zero,
    this.colors,
    this.edge,
    this.onTap,
    this.lift = 1,
  });

  final Widget child;
  final double radius;
  final EdgeInsetsGeometry padding;
  final List<Color>? colors;
  final Color? edge;
  final VoidCallback? onTap;

  /// Shadow strength: 0 flat, 1 normal.
  final double lift;

  @override
  Widget build(BuildContext context) {
    final body = Padding(padding: padding, child: child);
    return DecoratedBox(
      decoration: SaarthiGlass.of(context).frostBox(radius: radius, colors: colors, edge: edge, lift: lift),
      child: onTap == null
          ? body
          : Material(
              color: Colors.transparent,
              child: InkWell(borderRadius: BorderRadius.circular(radius), onTap: onTap, child: body),
            ),
    );
  }
}

class _BackdropPainter extends CustomPainter {
  const _BackdropPainter(this.glass);

  final SaarthiGlass glass;

  @override
  void paint(Canvas canvas, Size size) {
    final page = Offset.zero & size;
    canvas.drawRect(page, Paint()..shader = SaarthiGlass._down(glass.backdrop).createShader(page));
    void light(Offset at, double radius, double alpha) => canvas.drawRect(
          page,
          Paint()
            ..shader = RadialGradient(
              colors: [glass.blush.withValues(alpha: alpha), glass.blush.withValues(alpha: 0)],
            ).createShader(Rect.fromCircle(center: at, radius: radius)),
        );
    light(Offset(size.width * 0.5, size.height * 0.74), size.width * 0.8, 0.6);
    light(Offset(size.width * 0.02, size.height * 0.3), size.width * 0.6, 0.35);
  }

  @override
  bool shouldRepaint(_BackdropPainter old) => old.glass != glass;
}

/// Five rounded bars: "sound". Still by default; moves only while [active].
class WaveformIcon extends StatefulWidget {
  const WaveformIcon({super.key, this.size = 28, this.active = false});

  final double size;
  final bool active;

  @override
  State<WaveformIcon> createState() => _WaveformIconState();
}

class _WaveformIconState extends State<WaveformIcon> with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl = AnimationController(vsync: this, duration: SaarthiMotion.pulse);

  void _sync() {
    if (widget.active && !SaarthiMotion.reduced(context)) {
      if (!_ctrl.isAnimating) _ctrl.repeat();
    } else {
      _ctrl.stop();
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(WaveformIcon old) {
    super.didUpdateWidget(old);
    _sync();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: RepaintBoundary(
          child: CustomPaint(
            size: Size.square(widget.size),
            painter: _WaveformPainter(_ctrl, SaarthiPalette.of(context).ink),
          ),
        ),
      );
}

class _WaveformPainter extends CustomPainter {
  _WaveformPainter(this.t, this.color) : super(repaint: t);

  final Animation<double> t;
  final Color color;

  static const _heights = [0.22, 0.5, 0.95, 0.55, 0.22];

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.shortestSide;
    final paint = Paint()
      ..color = color
      ..strokeWidth = s * 0.075
      ..strokeCap = StrokeCap.round;
    for (var i = 0; i < _heights.length; i++) {
      final wave = 0.75 + 0.25 * math.cos(t.value * 2 * math.pi - i * 1.2);
      final half = s * 0.5 * _heights[i] * wave;
      final x = s * (0.1 + 0.2 * i);
      canvas.drawLine(Offset(x, s / 2 - half), Offset(x, s / 2 + half), paint);
    }
  }

  @override
  bool shouldRepaint(_WaveformPainter old) => old.color != color;
}

/// The long pill that says what Saarthi is doing ("Listening…"), with the waveform in front.
class SaarthiStatusPill extends StatelessWidget {
  const SaarthiStatusPill({super.key, required this.child, this.active = false, this.trailing});

  final Widget child;

  /// Moves the waveform. Only for an open microphone or Saarthi's own voice.
  final bool active;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    final glass = SaarthiGlass.of(context);
    return Container(
      constraints: const BoxConstraints(minHeight: 60),
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.sm, 6, SaarthiSpace.lg, 6),
      decoration: glass.paneBox(radius: 32),
      child: Row(
        children: [
          SaarthiIconDisc(size: 46, child: WaveformIcon(active: active)),
          const SizedBox(width: SaarthiSpace.md),
          Expanded(child: child),
          if (trailing != null) ...[const SizedBox(width: SaarthiSpace.sm), trailing!],
        ],
      ),
    );
  }
}

/// Text style inside a [SaarthiStatusPill].
TextStyle saarthiStatusStyle(SaarthiPalette p) =>
    TextStyle(fontSize: SaarthiType.body, fontStyle: FontStyle.italic, color: p.inkMuted, height: 1.3);

/// Soft round patch behind an icon.
class SaarthiIconDisc extends StatelessWidget {
  const SaarthiIconDisc({super.key, required this.child, this.size = 48});

  final Widget child;
  final double size;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Container(
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: RadialGradient(colors: [p.card, p.card.withValues(alpha: 0.25)]),
      ),
      child: child,
    );
  }
}

/// Round, raised icon button: settings, close, microphone and keyboard.
class SaarthiRoundButton extends StatelessWidget {
  const SaarthiRoundButton({
    super.key,
    required this.icon,
    required this.tooltip,
    required this.onPressed,
    this.size = 56,
    this.iconColor,
  });

  final IconData icon;
  final String tooltip;
  final VoidCallback onPressed;
  final double size;
  final Color? iconColor;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return DecoratedBox(
      decoration: SaarthiGlass.of(context).frostBox(radius: size / 2),
      child: IconButton(
        icon: Icon(icon, color: iconColor ?? p.ink, size: size * 0.46),
        tooltip: tooltip,
        onPressed: onPressed,
        style: IconButton.styleFrom(minimumSize: Size.square(size), fixedSize: Size.square(size)),
      ),
    );
  }
}

/// Background of filled buttons: the terracotta gradient, dimmed while pressed. A disabled button
/// keeps the plain theme colour.
Widget gradientButtonBackground(BuildContext context, Set<WidgetState> states, Widget? child) {
  final body = child ?? const SizedBox.shrink();
  if (states.contains(WidgetState.disabled)) return body;
  final glass = SaarthiGlass.of(context);
  return DecoratedBox(
    decoration: ShapeDecoration(
      shape: const StadiumBorder(),
      gradient: states.contains(WidgetState.pressed)
          ? SaarthiGlass._down([glass.button.last, glass.button.last])
          : glass.buttonGradient,
    ),
    child: body,
  );
}

/// For the few filled buttons with their own colour, such as the red ambulance button.
Widget plainButtonBackground(BuildContext context, Set<WidgetState> states, Widget? child) =>
    child ?? const SizedBox.shrink();
