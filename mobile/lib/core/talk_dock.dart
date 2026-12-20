import 'package:flutter/material.dart';

import 'app_language.dart';
import 'design_tokens.dart';
import 'saarthi_glass.dart';

/// Bottom of the home and voice screens: microphone on the left, keyboard on the right. The
/// keyboard button opens a text field between them.
class TalkDock extends StatelessWidget {
  const TalkDock({
    super.key,
    required this.lang,
    required this.typing,
    required this.controller,
    required this.micTooltip,
    required this.onMic,
    required this.onToggleTyping,
    required this.onSubmit,
    required this.micKey,
    required this.toggleKey,
    required this.fieldKey,
    required this.sendKey,
  });

  final AppLanguage lang;
  final bool typing;
  final TextEditingController controller;
  final String micTooltip;
  final VoidCallback onMic;
  final VoidCallback onToggleTyping;
  final VoidCallback onSubmit;
  final Key micKey, toggleKey, fieldKey, sendKey;

  static const double _button = 64;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.sm, SaarthiSpace.lg, SaarthiSpace.md),
        child: typing ? _typeRow(context) : _buttons(),
      );

  Widget _buttons() => Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          SaarthiRoundButton(
              key: micKey, icon: Icons.mic_none_rounded, tooltip: micTooltip, onPressed: onMic, size: _button),
          SaarthiRoundButton(
            key: toggleKey,
            icon: Icons.keyboard_alt_outlined,
            tooltip: pickLang(
              lang,
              en: 'Type instead',
              ta: 'தட்டச்சு செய்கிறேன்',
              hi: 'लिखकर बताएँ',
              kn: 'ಬದಲು ಟೈಪ್ ಮಾಡಿ', // NEEDS NATIVE REVIEW
              te: 'బదులుగా టైప్ చేయండి', // NEEDS NATIVE REVIEW
              ml: 'പകരം ടൈപ്പ് ചെയ്യൂ', // NEEDS NATIVE REVIEW
            ),
            onPressed: onToggleTyping,
            size: _button,
          ),
        ],
      );

  Widget _typeRow(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    return Row(
      children: [
        Expanded(
          child: DecoratedBox(
            decoration: glass.paneBox(radius: 30),
            child: TextField(
              key: fieldKey,
              controller: controller,
              autofocus: true,
              textInputAction: TextInputAction.send,
              onSubmitted: (_) => onSubmit(),
              decoration: InputDecoration(
                hintText: pickLang(
                  lang,
                  en: 'Type your request…',
                  ta: 'இங்கே தட்டச்சு செய்யவும்…',
                  hi: 'यहाँ लिखें…',
                  kn: 'ಇಲ್ಲಿ ಬರೆಯಿರಿ…',
                  te: 'ఇక్కడ టైప్ చేయండి…',
                  ml: 'ഇവിടെ ടൈപ്പ് ചെയ്യൂ…',
                ),
                border: _edge(p.outline),
                enabledBorder: _edge(p.outline),
                focusedBorder: _edge(p.primary, width: 2),
                contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
              ),
            ),
          ),
        ),
        const SizedBox(width: SaarthiSpace.sm),
        Ink(
          decoration: BoxDecoration(shape: BoxShape.circle, gradient: glass.buttonGradient),
          child: IconButton(
            key: sendKey,
            tooltip:
                pickLang(lang, en: 'Send', ta: 'அனுப்பு', hi: 'भेजें', kn: 'ಕಳುಹಿಸಿ', te: 'పంపండి', ml: 'അയക്കുക'),
            onPressed: onSubmit,
            icon: Icon(Icons.send_rounded, color: p.onPrimary),
            style: IconButton.styleFrom(minimumSize: const Size.square(SaarthiSize.primaryButton)),
          ),
        ),
      ],
    );
  }

  static OutlineInputBorder _edge(Color color, {double width = 1}) => OutlineInputBorder(
        borderRadius: BorderRadius.circular(30),
        borderSide: BorderSide(color: color, width: width),
      );
}
