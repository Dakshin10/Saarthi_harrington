import 'package:flutter/material.dart';

import 'app_language.dart';
import 'design_tokens.dart';
import 'saarthi_flower.dart';
import 'saarthi_fonts.dart';
import 'saarthi_glass.dart';

/// Shared pieces of the warm, glowing look: the Saarthi wordmark, list tiles and soft cards.
/// Surfaces come from saarthi_glass.dart and the flower from saarthi_flower.dart.

/// Label style for the big pill buttons (names the bundled family, as theme overrides must).
const kBigButtonText = TextStyle(
  fontFamily: SaarthiFonts.latin,
  fontFamilyFallback: SaarthiFonts.fallback,
  fontSize: 22,
  fontWeight: FontWeight.w700,
);

/// Flower + "Saarthi", with an optional line under the name.
class SaarthiWordmark extends StatelessWidget {
  const SaarthiWordmark({super.key, this.size = 28, this.label = 'Saarthi', this.tagline});

  final double size;
  final String label;
  final String? tagline;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final line = tagline;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        SaarthiFlower(size: size * (line == null ? 1.45 : 1.9)),
        SizedBox(width: size * 0.35),
        Flexible(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontFamily: SaarthiFonts.latin,
                  fontFamilyFallback: SaarthiFonts.fallback,
                  fontSize: size,
                  fontWeight: FontWeight.w700,
                  color: p.ink,
                  height: 1.15,
                ),
              ),
              if (line != null)
                Text(
                  line,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontFamily: SaarthiFonts.latin,
                    fontFamilyFallback: SaarthiFonts.fallback,
                    fontSize: 16,
                    fontWeight: SaarthiType.regular,
                    color: p.inkMuted,
                    height: 1.3,
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

/// "Saarthi" in the language of the screen.
String saarthiName(AppLanguage lang) =>
    pickLang(lang, en: 'Saarthi', ta: 'சாரதி', hi: 'सारथी', kn: 'ಸಾರಥಿ', te: 'సారథి', ml: 'സാരഥി');

/// The line under the name.
String saarthiTagline(AppLanguage lang) => pickLang(
      lang,
      en: 'Your digital companion',
      ta: 'உங்கள் டிஜிட்டல் துணை',
      hi: 'आपका डिजिटल साथी',
      kn: 'ನಿಮ್ಮ ಡಿಜಿಟಲ್ ಸಂಗಾತಿ', // NEEDS NATIVE REVIEW
      te: 'మీ డిజిటల్ తోడు', // NEEDS NATIVE REVIEW
      ml: 'നിങ്ങളുടെ ഡിജിറ്റൽ കൂട്ട്', // NEEDS NATIVE REVIEW
    );

/// Peach rounded square holding an icon.
class IconBadge extends StatelessWidget {
  const IconBadge({super.key, required this.icon, this.size = 56, this.color});

  final IconData icon;
  final double size;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: p.card, borderRadius: BorderRadius.circular(size * 0.3)),
      child: Icon(icon, color: color ?? p.primary, size: size * 0.52),
    );
  }
}

/// Card with a light edge and a soft warm shadow.
BoxDecoration softCard(SaarthiPalette p, {double radius = SaarthiRadius.card}) =>
    SaarthiGlass.forPalette(p).paneBox(radius: radius);

/// Row tile: icon badge, title, subtitle, chevron.
class SaarthiMenuTile extends StatelessWidget {
  const SaarthiMenuTile({
    super.key,
    required this.icon,
    required this.title,
    this.subtitle,
    required this.onTap,
    this.trailing,
    this.semanticsLabel,
  });

  final IconData icon;
  final String title;
  final String? subtitle;
  final VoidCallback onTap;
  final Widget? trailing;
  final String? semanticsLabel;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaarthiSpace.md),
      child: Semantics(
        button: true,
        label: semanticsLabel ?? (subtitle == null ? title : '$title. $subtitle'),
        excludeSemantics: true,
        child: DecoratedBox(
          decoration: softCard(p),
          child: Material(
            color: Colors.transparent,
            child: InkWell(
              borderRadius: BorderRadius.circular(SaarthiRadius.card),
              onTap: onTap,
              child: ConstrainedBox(
                constraints: const BoxConstraints(minHeight: 84),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.md),
                  child: Row(
                    children: [
                      IconBadge(icon: icon),
                      const SizedBox(width: SaarthiSpace.lg),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(title,
                                style:
                                    TextStyle(fontSize: SaarthiType.title, fontWeight: SaarthiType.bold, color: p.ink)),
                            if (subtitle != null) ...[
                              const SizedBox(height: 2),
                              Text(subtitle!, style: TextStyle(fontSize: 16, color: p.inkMuted, height: 1.3)),
                            ],
                          ],
                        ),
                      ),
                      const SizedBox(width: SaarthiSpace.sm),
                      trailing ?? Icon(Icons.chevron_right_rounded, color: p.ink, size: 32),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Pale green reassurance card ("For your safety", "Your information is private").
class SaarthiInfoCard extends StatelessWidget {
  const SaarthiInfoCard({super.key, required this.icon, required this.title, required this.body});

  final IconData icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Container(
      padding: const EdgeInsets.all(SaarthiSpace.lg),
      decoration: BoxDecoration(
        color: p.successBg,
        borderRadius: BorderRadius.circular(SaarthiRadius.card),
        border: Border.all(color: p.success.withValues(alpha: 0.25)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: p.success, size: 40),
          const SizedBox(width: SaarthiSpace.lg),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title,
                    style: TextStyle(fontSize: SaarthiType.title, fontWeight: SaarthiType.bold, color: p.success)),
                const SizedBox(height: SaarthiSpace.xs),
                Text(body, style: TextStyle(fontSize: 16, color: p.ink, height: 1.35)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Page title + subtitle block in the mockup style.
class SaarthiPageTitle extends StatelessWidget {
  const SaarthiPageTitle({super.key, required this.title, this.subtitle});

  final String title;
  final String? subtitle;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Semantics(
          header: true,
          child: Text(title, style: TextStyle(fontSize: 32, fontWeight: SaarthiType.bold, color: p.ink, height: 1.15)),
        ),
        if (subtitle != null) ...[
          const SizedBox(height: SaarthiSpace.xs),
          Text(subtitle!, style: TextStyle(fontSize: SaarthiType.body, color: p.inkMuted, height: 1.35)),
        ],
      ],
    );
  }
}
