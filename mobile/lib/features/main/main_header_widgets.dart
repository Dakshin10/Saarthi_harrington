import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_ui.dart';
import '../../core/user_profile.dart';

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
            en: 'Good morning',
            ta: 'காலை வணக்கம்',
            hi: 'सुप्रभात',
            kn: 'ಶುಭೋದಯ',
            te: 'శుభోదయం',
            ml: 'സുപ്രഭാതം')
        : hour < 17
            ? pickLang(lang,
                en: 'Good afternoon',
                ta: 'மதிய வணக்கம்',
                hi: 'नमस्कार',
                kn: 'ನಮಸ್ಕಾರ',
                te: 'నమస్కారం',
                ml: 'നമസ്കാരം')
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
                  fontFamily: kSerifFamily,
                  fontFamilyFallback: kSerifFallback,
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
      child: Material(
        color: p.surface,
        shape: StadiumBorder(side: BorderSide(color: p.outline)),
        child: InkWell(
          key: const Key('home_language_chip'),
          customBorder: const StadiumBorder(),
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: SaarthiSize.minTarget),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg),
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
    );
  }
}

/// Shows whether Accessibility + Overlay permissions are ready for guidance.
class MainStatusChip extends StatelessWidget {
  const MainStatusChip({super.key, required this.lang, required this.ready});

  final AppLanguage lang;
  final bool ready;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final fg = ready ? p.success : p.primary;
    return Semantics(
      liveRegion: true,
      child: Container(
        key: const Key('home_ready_badge'),
        constraints: const BoxConstraints(minHeight: SaarthiSize.minTarget),
        padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md),
        decoration: ShapeDecoration(
          color: ready ? p.successBg : p.card,
          shape: StadiumBorder(side: BorderSide(color: fg.withValues(alpha: 0.4))),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(ready ? Icons.check_circle_rounded : Icons.info_outline_rounded, size: 20, color: fg),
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
                style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: fg),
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

/// Primary "Talk to Saarthi" microphone button with soft concentric halo.
class MainTalkButton extends StatelessWidget {
  const MainTalkButton({super.key, required this.label, required this.hint, required this.onTap});

  final String label;
  final String hint;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Semantics(
      button: true,
      label: '$label. $hint',
      excludeSemantics: true,
      child: Column(
        children: [
          Container(
            width: 196,
            height: 196,
            decoration: BoxDecoration(shape: BoxShape.circle, color: p.accent.withValues(alpha: 0.12)),
            alignment: Alignment.center,
            child: Container(
              width: 168,
              height: 168,
              decoration: BoxDecoration(shape: BoxShape.circle, color: p.accent.withValues(alpha: 0.16)),
              alignment: Alignment.center,
              child: Material(
                key: const Key('primary_action'),
                color: p.primary,
                shape: const CircleBorder(),
                elevation: 6,
                shadowColor: p.primary.withValues(alpha: 0.4),
                child: InkWell(
                  customBorder: const CircleBorder(),
                  onTap: onTap,
                  child: SizedBox.square(
                    dimension: 136,
                    child: Icon(Icons.mic_none_rounded, color: p.onPrimary, size: 72),
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: SaarthiSpace.sm),
          Text(
            label,
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: SaarthiType.title, fontWeight: SaarthiType.bold, color: p.ink),
          ),
        ],
      ),
    );
  }
}

/// Unmistakable red colors used on the Family card icon/border when not connected to the website.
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

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final familyColor = familyConnected
        ? p.success
        : (isDark ? kFamilyDisconnectedDark : kFamilyDisconnectedLight);

    final medLabel = pickLang(lang,
        en: 'Medicines',
        ta: 'மருந்துகள்',
        hi: 'दवाइयाँ',
        kn: 'ಔಷಧಿಗಳು',
        te: 'మందులు',
        ml: 'മരുന്നുകൾ');
    final famLabel = pickLang(lang,
        en: 'Family',
        ta: 'குடும்பம்',
        hi: 'परिवार',
        kn: 'ಕುಟುಂಬ',
        te: 'కుటుంబం',
        ml: 'കുടുംബം');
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
      iconWidget: MedicineBottleIcon(
        key: const Key('main_medicines_icon'),
        color: p.primary,
      ),
      label: medLabel,
      onTap: onMedicines,
    );
    final famCard = _DestinationCard(
      key: const Key('main_family_card'),
      iconWidget: FamilyPeopleIcon(
        key: const Key('main_family_icon'),
        color: familyColor,
      ),
      label: famLabel,
      semanticsLabel: '$famLabel, $familyStatusLabel',
      borderColor: familyColor.withValues(alpha: 0.45),
      borderWidth: 1.5,
      onTap: onFamily,
    );

    final bigText = MediaQuery.textScalerOf(context).scale(10) > 16;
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
    required this.iconWidget,
    required this.label,
    this.semanticsLabel,
    this.borderColor,
    this.borderWidth = 1.0,
    required this.onTap,
  });

  final Widget iconWidget;
  final String label;
  final String? semanticsLabel;
  final Color? borderColor;
  final double borderWidth;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final baseDecoration = softCard(p);
    final decoration = borderColor == null
        ? baseDecoration
        : baseDecoration.copyWith(
            border: Border.all(color: borderColor!, width: borderWidth),
          );
    return Semantics(
      button: true,
      label: semanticsLabel ?? label,
      excludeSemantics: true,
      child: DecoratedBox(
        decoration: decoration,
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            borderRadius: BorderRadius.circular(SaarthiRadius.card),
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 84),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md, vertical: SaarthiSpace.md),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    iconWidget,
                    const SizedBox(width: 10),
                    Flexible(
                      child: Text(
                        label,
                        textAlign: TextAlign.center,
                        style: TextStyle(fontSize: 20, fontWeight: SaarthiType.bold, color: p.ink),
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

/// Rounded-outline pill bottle icon with a centered plus sign matching the Medicines button mockup.
class MedicineBottleIcon extends StatelessWidget {
  const MedicineBottleIcon({super.key, required this.color, this.size = 34});

  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: SizedBox.square(
          dimension: size,
          child: CustomPaint(painter: _MedicineBottlePainter(color)),
        ),
      );
}

class _MedicineBottlePainter extends CustomPainter {
  const _MedicineBottlePainter(this.color);

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.shortestSide;
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = s * 0.085
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    // Rounded pill bottle cap.
    final cap = RRect.fromRectAndRadius(
      Rect.fromLTWH(s * 0.30, s * 0.10, s * 0.40, s * 0.13),
      Radius.circular(s * 0.045),
    );
    canvas.drawRRect(cap, paint);

    // Bottle neck, sloped shoulders, and rounded body.
    final body = Path()
      ..moveTo(s * 0.34, s * 0.28)
      ..lineTo(s * 0.34, s * 0.32)
      ..quadraticBezierTo(s * 0.21, s * 0.36, s * 0.21, s * 0.45)
      ..lineTo(s * 0.21, s * 0.80)
      ..quadraticBezierTo(s * 0.21, s * 0.90, s * 0.31, s * 0.90)
      ..lineTo(s * 0.69, s * 0.90)
      ..quadraticBezierTo(s * 0.79, s * 0.90, s * 0.79, s * 0.80)
      ..lineTo(s * 0.79, s * 0.45)
      ..quadraticBezierTo(s * 0.79, s * 0.36, s * 0.66, s * 0.32)
      ..lineTo(s * 0.66, s * 0.28)
      ..close();
    canvas.drawPath(body, paint);

    // Centered plus cross.
    canvas.drawLine(Offset(s * 0.39, s * 0.63), Offset(s * 0.61, s * 0.63), paint);
    canvas.drawLine(Offset(s * 0.50, s * 0.52), Offset(s * 0.50, s * 0.74), paint);
  }

  @override
  bool shouldRepaint(_MedicineBottlePainter oldDelegate) => oldDelegate.color != color;
}

/// Rounded-outline two-person icon matching the Family button mockup.
class FamilyPeopleIcon extends StatelessWidget {
  const FamilyPeopleIcon({super.key, required this.color, this.size = 36});

  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: SizedBox.square(
          dimension: size,
          child: CustomPaint(painter: _FamilyPeoplePainter(color)),
        ),
      );
}

class _FamilyPeoplePainter extends CustomPainter {
  const _FamilyPeoplePainter(this.color);

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.shortestSide;
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = s * 0.08
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    // Front-left person head and shoulders.
    canvas.drawCircle(Offset(s * 0.36, s * 0.31), s * 0.135, paint);
    final frontBody = Path()
      ..moveTo(s * 0.12, s * 0.80)
      ..cubicTo(s * 0.12, s * 0.48, s * 0.60, s * 0.48, s * 0.60, s * 0.80)
      ..close();
    canvas.drawPath(frontBody, paint);

    // Back-right person head and curved shoulder behind the front person.
    canvas.drawCircle(Offset(s * 0.69, s * 0.38), s * 0.105, paint);
    final backBody = Path()
      ..moveTo(s * 0.56, s * 0.61)
      ..cubicTo(s * 0.68, s * 0.55, s * 0.88, s * 0.61, s * 0.88, s * 0.80)
      ..lineTo(s * 0.60, s * 0.80);
    canvas.drawPath(backBody, paint);
  }

  @override
  bool shouldRepaint(_FamilyPeoplePainter oldDelegate) => oldDelegate.color != color;
}
