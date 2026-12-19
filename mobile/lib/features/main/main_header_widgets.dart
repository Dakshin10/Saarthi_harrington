import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_fonts.dart';
import '../../core/saarthi_ui.dart';
import '../../core/user_profile.dart';
import 'home_scenery.dart';

/// The flower and the Saarthi name on the left, the round Settings button on the right.
class MainTopBar extends StatelessWidget {
  const MainTopBar({super.key, required this.lang, required this.onSettings});

  final AppLanguage lang;
  final VoidCallback onSettings;

  static const double _flower = 38;
  static const double _name = 30;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Row(
      children: [
        const HomeFlower(size: _flower),
        const SizedBox(width: SaarthiSpace.sm),
        Expanded(
          child: Text(
            saarthiName(lang),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontFamily: SaarthiFonts.serif,
              fontFamilyFallback: SaarthiFonts.serifFallback,
              fontSize: _name,
              fontWeight: SaarthiType.bold,
              color: p.ink,
              height: 1.2,
            ),
          ),
        ),
        IconButton(
          key: const Key('main_settings_btn'),
          icon: Icon(Icons.settings_outlined, color: p.ink, size: 24),
          tooltip: pickLang(lang,
              en: 'Settings',
              ta: 'அமைப்புகள்',
              hi: 'सेटिंग्स',
              kn: 'ಸೆಟ್ಟಿಂಗ್ಸ್',
              te: 'సెట్టింగ్స్',
              ml: 'സെറ്റിംഗ്സ്'),
          onPressed: onSettings,
          style: IconButton.styleFrom(
            backgroundColor: p.card,
            fixedSize: const Size.square(SaarthiSize.minTarget),
            minimumSize: const Size.square(SaarthiSize.minTarget),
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
                  fontFamily: SaarthiFonts.serif,
                  fontFamilyFallback: SaarthiFonts.serifFallback,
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
                hour < 17 ? Icons.wb_sunny_rounded : Icons.nights_stay_rounded,
                color: p.accent,
                size: 28,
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
        decoration: ShapeDecoration(color: p.surface, shape: StadiumBorder(side: BorderSide(color: p.outline))),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            key: const Key('home_language_chip'),
            customBorder: const StadiumBorder(),
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: SaarthiSize.minTarget),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.translate_rounded, size: 20, color: p.primary),
                    const SizedBox(width: SaarthiSpace.sm),
                    Text(
                      lang.nativeName,
                      style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: p.ink),
                    ),
                    Icon(Icons.expand_more_rounded, color: p.inkMuted),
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
    final color = ready ? p.success : p.accentInk;
    return Semantics(
      liveRegion: true,
      child: Container(
        key: const Key('home_ready_badge'),
        constraints: const BoxConstraints(minHeight: SaarthiSize.minTarget),
        padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md),
        decoration: ShapeDecoration(
          color: ready ? p.successBg : p.card,
          shape: StadiumBorder(side: BorderSide(color: color.withValues(alpha: 0.4))),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(ready ? Icons.check_circle_rounded : Icons.info_outline_rounded, size: 20, color: color),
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

/// Honest status chip shown while Smart sight is on (no tap action, so Settings stays single-entry).
class MainSmartSightChip extends StatelessWidget {
  const MainSmartSightChip({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Container(
      key: const Key('home_smart_sight_chip'),
      constraints: const BoxConstraints(minHeight: SaarthiSize.minTarget),
      padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md),
      decoration: ShapeDecoration(
        color: p.card,
        shape: StadiumBorder(side: BorderSide(color: p.accentInk.withValues(alpha: 0.4))),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.visibility_outlined, size: 20, color: p.accentInk),
          const SizedBox(width: SaarthiSpace.sm),
          Flexible(
            child: Text(
              pickLang(
                lang,
                en: 'Smart sight on',
                ta: 'ஸ்மார்ட் பார்வை இயக்கத்தில்',
                hi: 'स्मार्ट दृष्टि चालू',
                kn: 'ಸ್ಮಾರ್ಟ್ ದೃಷ್ಟಿ ಆನ್',
                te: 'స్మార్ట్ దృష్టి ఆన్',
                ml: 'സ്മാർട്ട് കാഴ്ച ഓൺ',
              ),
              style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: p.accentInk),
            ),
          ),
        ],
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

/// Unmistakable red colors used on the Family card's status dot when not connected to the website.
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

  static const double _iconSize = 28;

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
      icon: Icon(Icons.medication_outlined, color: p.primary, size: _iconSize),
      label: medLabel,
      onTap: onMedicines,
    );
    final famCard = _DestinationCard(
      key: const Key('main_family_card'),
      icon: _FamilyIcon(dot: familyColor, size: _iconSize),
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
    required this.onTap,
  });

  final Widget icon;
  final String label;
  final String? semanticsLabel;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Semantics(
      button: true,
      label: semanticsLabel ?? label,
      excludeSemantics: true,
      child: DecoratedBox(
        decoration: softCard(p),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            borderRadius: BorderRadius.circular(SaarthiRadius.card),
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 76),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md, vertical: SaarthiSpace.md),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    icon,
                    const SizedBox(width: 10),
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

/// QR code (scanning one links a family member), with a dot that shows whether the link is up.
class _FamilyIcon extends StatelessWidget {
  const _FamilyIcon({required this.dot, required this.size});

  final Color dot;
  final double size;

  static const double _dot = 12;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Stack(
      clipBehavior: Clip.none,
      children: [
        Icon(Icons.qr_code_2_rounded, color: p.primary, size: size),
        Positioned(
          top: -_dot / 3,
          right: -_dot / 3,
          child: Container(
            key: const Key('main_family_status_dot'),
            width: _dot,
            height: _dot,
            decoration: BoxDecoration(
              color: dot,
              shape: BoxShape.circle,
              border: Border.all(color: p.surface, width: 2),
            ),
          ),
        ),
      ],
    );
  }
}
