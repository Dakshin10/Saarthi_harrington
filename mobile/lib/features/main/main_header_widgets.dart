import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_flower.dart';
import '../../core/saarthi_fonts.dart';
import '../../core/saarthi_glass.dart';
import '../../core/saarthi_ui.dart';
import '../../core/user_profile.dart';
import 'destination_icons.dart';

/// Height of the language and "Ready to help" chips.
const double kMainChipHeight = 52;

/// The Saarthi flower, name and "Your digital companion" on the left, the round glass Settings
/// button on the right.
class MainTopBar extends StatelessWidget {
  const MainTopBar({super.key, required this.lang, required this.onSettings});

  final AppLanguage lang;
  final VoidCallback onSettings;

  static const double _flower = 54;

  static String tagline(AppLanguage lang) => pickLang(
        lang,
        en: 'Your digital companion',
        ta: 'உங்கள் டிஜிட்டல் துணை', // NEEDS NATIVE REVIEW
        hi: 'आपका डिजिटल साथी', // NEEDS NATIVE REVIEW
        kn: 'ನಿಮ್ಮ ಡಿಜಿಟಲ್ ಜೊತೆಗಾರ', // NEEDS NATIVE REVIEW
        te: 'మీ డిజిటల్ తోడు', // NEEDS NATIVE REVIEW
        ml: 'നിങ്ങളുടെ ഡിജിറ്റൽ കൂട്ടുകാരൻ', // NEEDS NATIVE REVIEW
      );

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(child: SaarthiTitle(lang: lang, subtitle: tagline(lang), flower: _flower)),
        const SizedBox(width: SaarthiSpace.sm),
        SaarthiRoundButton(
          key: const Key('main_settings_btn'),
          icon: Icons.settings_outlined,
          tooltip: pickLang(lang,
              en: 'Settings',
              ta: 'அமைப்புகள்',
              hi: 'सेटिंग्स',
              kn: 'ಸೆಟ್ಟಿಂಗ್ಸ್',
              te: 'సెట్టింగ్స్',
              ml: 'സെറ്റിംഗ്സ്'),
          onPressed: onSettings,
        ),
      ],
    );
  }
}

/// The real Saarthi flower beside the name, with one smaller line under it. Shared by the home and
/// conversation headers so the brand looks the same on both.
class SaarthiTitle extends StatelessWidget {
  const SaarthiTitle({
    super.key,
    required this.lang,
    required this.subtitle,
    this.flower = 54,
    this.nameSize = 32,
    this.subtitleKey,
    this.liveSubtitle = false,
  });

  final AppLanguage lang;
  final String subtitle;
  final double flower;
  final double nameSize;
  final Key? subtitleKey;

  /// Screen readers announce subtitle changes ("Listening…").
  final bool liveSubtitle;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Row(
      children: [
        SaarthiFlower(size: flower),
        const SizedBox(width: SaarthiSpace.md),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                saarthiName(lang),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontFamily: SaarthiFonts.latin,
                  fontFamilyFallback: SaarthiFonts.fallback,
                  fontSize: nameSize,
                  fontWeight: SaarthiType.bold,
                  color: p.ink,
                  height: 1.1,
                ),
              ),
              Semantics(
                liveRegion: liveSubtitle,
                child: Text(
                  subtitle,
                  key: subtitleKey,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontSize: 16, color: p.inkMuted, height: 1.3),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

/// Personalized time-of-day greeting using the user's saved name when available.
class MainGreetingHeader extends StatelessWidget {
  const MainGreetingHeader({super.key, required this.lang, required this.hour});

  final AppLanguage lang;
  final int hour;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final base = hour < 12
        ? pickLang(lang,
            en: 'Good morning', ta: 'காலை வணக்கம்', hi: 'सुप्रभात', kn: 'ಶುಭೋದಯ', te: 'శుభోదయం', ml: 'സുപ്രഭാതം')
        : hour < 17
            ? pickLang(lang,
                en: 'Good afternoon', ta: 'மதிய வணக்கம்', hi: 'नमस्कार', kn: 'ನಮಸ್ಕಾರ', te: 'నమస్కారం', ml: 'നമസ്കാരം')
            : pickLang(lang,
                en: 'Good evening',
                ta: 'மாலை வணக்கம்',
                hi: 'शुभ संध्या',
                kn: 'ಶುಭ ಸಂಜೆ',
                te: 'శుభ సాయంత్రం',
                ml: 'ശుഭ സായാഹ്നം');

    return ValueListenableBuilder<UserProfile>(
      valueListenable: UserProfileStore.current,
      builder: (context, profile, _) {
        final name = profile.name?.trim();
        final text = (name != null && name.isNotEmpty) ? '$base, $name!' : '$base!';
        return Row(
          key: const Key('main_greeting'),
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            Flexible(
              child: Text(
                text,
                style: TextStyle(
                  fontFamily: SaarthiFonts.latin,
                  fontFamilyFallback: SaarthiFonts.fallback,
                  fontSize: SaarthiType.display,
                  fontWeight: SaarthiType.bold,
                  color: p.ink,
                  height: 1.2,
                ),
              ),
            ),
            const SizedBox(width: SaarthiSpace.sm),
            ExcludeSemantics(
              child: Icon(
                hour < 17 ? Icons.wb_sunny_rounded : Icons.nightlight_round,
                color: p.accent,
                size: 32,
              ),
            ),
          ],
        );
      },
    );
  }
}

/// Current UI language chip; opens the language picker grid.
class MainLanguageChip extends StatelessWidget {
  const MainLanguageChip({super.key, required this.lang, required this.onTap});

  final AppLanguage lang;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Semantics(
      button: true,
      label: pickLang(lang, en: 'Language', ta: 'மொழி', hi: 'भाषा', kn: 'ಭಾಷೆ', te: 'భాష', ml: 'ഭാഷ'),
      child: DecoratedBox(
        decoration: SaarthiGlass.of(context).frostBox(radius: kMainChipHeight / 2),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            key: const Key('home_language_chip'),
            customBorder: const StadiumBorder(),
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: kMainChipHeight),
              child: Padding(
                padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, 0, SaarthiSpace.md, 0),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.translate_rounded, size: 22, color: p.ink),
                    const SizedBox(width: SaarthiSpace.sm),
                    Text(
                      lang.nativeName,
                      style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: p.ink),
                    ),
                    const SizedBox(width: SaarthiSpace.xs),
                    Icon(Icons.keyboard_arrow_down_rounded, color: p.ink),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Shows whether Accessibility + Overlay permissions are ready for guidance.
class MainStatusPill extends StatelessWidget {
  const MainStatusPill({super.key, required this.lang, required this.ready});

  final AppLanguage lang;
  final bool ready;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    final color = ready ? p.success : p.accentInk;
    return Semantics(
      liveRegion: true,
      child: Container(
        key: const Key('home_ready_badge'),
        constraints: const BoxConstraints(minHeight: kMainChipHeight),
        padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg),
        decoration: glass.frostBox(
          radius: kMainChipHeight / 2,
          colors: ready ? glass.sage : null,
          edge: ready ? Color.alphaBlend(p.success.withValues(alpha: 0.18), glass.rim) : null,
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(ready ? Icons.check_circle_rounded : Icons.info_outline_rounded, size: 24, color: color),
            const SizedBox(width: SaarthiSpace.sm),
            Flexible(
              child: Text(
                ready
                    ? pickLang(lang,
                        en: 'Ready to help',
                        ta: 'உதவத் தயார்',
                        hi: 'मदद के लिए तैयार',
                        kn: 'ಸಹಾಯಕ್ಕೆ ಸಿದ್ಧ',
                        te: 'సహాయానికి సిద్ధం',
                        ml: 'സഹായിക്കാൻ തയ്യാർ')
                    : pickLang(lang,
                        en: 'Setup needed',
                        ta: 'அமைப்பு தேவை',
                        hi: 'सेटअप ज़रूरी',
                        kn: 'ಸೆಟಪ್ ಬೇಕು',
                        te: 'సెటప్ అవసరం',
                        ml: 'സെറ്റപ്പ് ആവശ്യമാണ്'),
                style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: color),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Shown only when a permission Saarthi needs to guide is missing; names exactly which one.
class MainSetupCard extends StatelessWidget {
  const MainSetupCard({super.key, required this.lang, required this.a11yOff, required this.overlayOff});

  final AppLanguage lang;
  final bool a11yOff;
  final bool overlayOff;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final a11yName = pickLang(lang,
        en: 'Accessibility',
        ta: 'அணுகல்தன்மை',
        hi: 'एक्सेसिबिलिटी',
        kn: 'ಆಕ್ಸೆಸಿಬಿಲಿಟಿ',
        te: 'యాక్సెసిబిలిటీ',
        ml: 'ആക്സസിബിലിറ്റി');
    final overlayName = pickLang(lang,
        en: 'Show over other apps',
        ta: 'பிற ஆப்களின் மேல் காட்டு',
        hi: 'दूसरे ऐप्स के ऊपर दिखाएँ',
        kn: 'ಇತರ ಆಪ್‌ಗಳ ಮೇಲೆ ತೋರಿಸಿ',
        te: 'ఇతర యాప్‌లపై చూపించు',
        ml: 'മറ്റ് ആപ്പുകൾക്ക് മുകളിൽ കാണിക്കുക');
    final title = a11yOff
        ? pickLang(lang,
            en: 'Accessibility is turned off',
            ta: 'அணுகல்தன்மை அணைக்கப்பட்டுள்ளது',
            hi: 'एक्सेसिबिलिटी बंद है',
            kn: 'ಆಕ್ಸೆಸಿಬಿಲಿಟಿ ಆಫ್ ಆಗಿದೆ',
            te: 'యాక్సెసిబిలిటీ ఆఫ్‌లో ఉంది',
            ml: 'ആക്സസിബിലിറ്റി ഓഫാണ്')
        : pickLang(lang,
            en: '"Show over other apps" is off',
            ta: '"பிற ஆப்களின் மேல் காட்டு" அணைக்கப்பட்டுள்ளது',
            hi: '"दूसरे ऐप्स के ऊपर दिखाएँ" बंद है',
            kn: '"ಇತರ ಆಪ್‌ಗಳ ಮೇಲೆ ತೋರಿಸಿ" ಆಫ್ ಆಗಿದೆ',
            te: '"ఇతర యాప్‌లపై చూపించు" ఆఫ్‌లో ఉంది',
            ml: '"മറ്റ് ആപ്പുകൾക്ക് മുകളിൽ കാണിക്കുക" ഓഫാണ്');
    return Container(
      padding: const EdgeInsets.all(SaarthiSpace.lg),
      decoration: softCard(p),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const IconBadge(icon: Icons.settings_accessibility_rounded, size: 44),
              const SizedBox(width: SaarthiSpace.md),
              Expanded(child: Text(title, style: Theme.of(context).textTheme.titleMedium)),
            ],
          ),
          const SizedBox(height: SaarthiSpace.sm),
          Text(
            pickLang(lang,
                en: 'Turn this on so Saarthi can show you where to tap.',
                ta: 'எங்கே தட்டுவது என்று காட்ட இதை இயக்கவும்.',
                hi: 'कहाँ दबाना है दिखाने के लिए इसे चालू करें।',
                kn: 'ಎಲ್ಲಿ ಒತ್ತಬೇಕು ಎಂದು ಸಾರಥಿ ತೋರಿಸಲು ಇದನ್ನು ಆನ್ ಮಾಡಿ.',
                te: 'ఎక్కడ నొక్కాలో సారథి చూపించడానికి దీన్ని ఆన్ చేయండి.',
                ml: 'എവിടെ ടാപ്പ് ചെയ്യണമെന്ന് സാരഥി കാണിക്കാൻ ഇത് ഓൺ ചെയ്യൂ.'),
            style: TextStyle(fontSize: SaarthiType.body, color: p.inkMuted),
          ),
          const SizedBox(height: SaarthiSpace.md),
          Wrap(
            spacing: SaarthiSpace.sm,
            runSpacing: SaarthiSpace.sm,
            children: [
              if (a11yOff) OutlinedButton(onPressed: SaarthiBridge.openAccessibilitySettings, child: Text(a11yName)),
              if (overlayOff) OutlinedButton(onPressed: SaarthiBridge.openOverlaySettings, child: Text(overlayName)),
            ],
          ),
        ],
      ),
    );
  }
}

/// Unmistakable red colors of the Family card's icon and border when not connected to the website.
const Color kFamilyDisconnectedLight = Color(0xFFC62828);
const Color kFamilyDisconnectedDark = Color(0xFFFF6B6B);

/// Two destination cards on the main screen: Medicines and Family.
class MainDestinationCards extends StatelessWidget {
  const MainDestinationCards({
    super.key,
    required this.lang,
    this.familyConnected = false,
    required this.onMedicines,
    required this.onFamily,
  });

  final AppLanguage lang;
  final bool familyConnected;
  final VoidCallback onMedicines;
  final VoidCallback onFamily;

  static const double _iconSize = 40;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final familyColor = familyConnected ? p.success : (isDark ? kFamilyDisconnectedDark : kFamilyDisconnectedLight);

    final medLabel =
        pickLang(lang, en: 'Medicines', ta: 'மருந்துகள்', hi: 'दवाइयाँ', kn: 'ಔಷಧಿಗಳು', te: 'మందులు', ml: 'മരുന്നുകൾ');
    final famLabel =
        pickLang(lang, en: 'Family', ta: 'குடும்பம்', hi: 'परिवार', kn: 'ಕುಟುಂಬ', te: 'కుటుంబం', ml: 'കുടുംബം');
    final familyStatusLabel = familyConnected
        ? pickLang(lang,
            en: 'Connected',
            ta: 'இணைக்கப்பட்டது',
            hi: 'जुड़ा हुआ',
            kn: 'ಸಂಪರ್ಕಗೊಂಡಿದೆ',
            te: 'కనెక్ట్ అయింది',
            ml: 'ബന്ധിപ്പിച്ചു')
        : pickLang(lang,
            en: 'Not connected',
            ta: 'இணைக்கப்படவில்லை',
            hi: 'जुड़ा नहीं है',
            kn: 'ಸಂಪರ್ಕಗೊಂಡಿಲ್ಲ',
            te: 'కనెక్ట్ కాలేదు',
            ml: 'ബന്ധിപ്പിച്ചിട്ടില്ല');

    final medCard = _DestinationCard(
      key: const Key('main_medicines_card'),
      icon: DestinationIcon(DestinationDrawing.medicines, color: p.primary, size: _iconSize),
      label: medLabel,
      onTap: onMedicines,
    );
    final famCard = _DestinationCard(
      key: const Key('main_family_card'),
      icon: DestinationIcon(
        DestinationDrawing.family,
        key: const Key('main_family_icon'),
        color: familyColor,
        size: _iconSize,
      ),
      border: familyColor.withValues(alpha: 0.5),
      label: famLabel,
      semanticsLabel: '$famLabel, $familyStatusLabel',
      onTap: onFamily,
    );

    final bigText = MediaQuery.textScalerOf(context).scale(10) > 11;
    if (bigText) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          medCard,
          const SizedBox(height: SaarthiSpace.md),
          famCard,
        ],
      );
    }
    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(child: medCard),
          const SizedBox(width: SaarthiSpace.md),
          Expanded(child: famCard),
        ],
      ),
    );
  }
}

class _DestinationCard extends StatelessWidget {
  const _DestinationCard({
    super.key,
    required this.icon,
    required this.label,
    this.semanticsLabel,
    this.border,
    required this.onTap,
  });

  final Widget icon;
  final String label;
  final String? semanticsLabel;

  /// Replaces the card's own edge, to show a state.
  final Color? border;
  final VoidCallback onTap;

  static const double _radius = 28;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final edge = border;
    final card = SaarthiGlass.of(context).frostBox(radius: _radius);
    return Semantics(
      button: true,
      label: semanticsLabel ?? label,
      excludeSemantics: true,
      child: DecoratedBox(
        decoration: edge == null ? card : card.copyWith(border: Border.all(color: edge, width: 1.5)),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            borderRadius: BorderRadius.circular(_radius),
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 88),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.md),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    icon,
                    const SizedBox(width: SaarthiSpace.lg),
                    Flexible(
                      // Long names shrink a little instead of breaking inside the word.
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text(
                          label,
                          textAlign: TextAlign.center,
                          style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: p.ink),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
