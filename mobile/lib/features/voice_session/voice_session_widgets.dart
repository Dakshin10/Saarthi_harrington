import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_ui.dart';
import 'voice_session_copy.dart';
import 'voice_session_types.dart';

/// Top bar with Close (X) and the Saarthi wordmark.
class VoiceSessionTopBar extends StatelessWidget {
  const VoiceSessionTopBar({super.key, required this.lang, required this.onClose});

  final AppLanguage lang;
  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Row(
      children: [
        IconButton(
          key: const Key('voice_session_close'),
          tooltip: pickLang(
            lang,
            en: 'Close voice screen',
            ta: 'குரல் திரையை மூடு',
            hi: 'आवाज़ स्क्रीन बंद करें',
            kn: 'ಧ್ವನಿ ಪರದೆ ಮುಚ್ಚಿ', // NEEDS NATIVE REVIEW
            te: 'వాయిస్ స్క్రీన్ మూసివేయండి', // NEEDS NATIVE REVIEW
            ml: 'വോയിസ് സ്ക്രീൻ അടയ്ക്കുക', // NEEDS NATIVE REVIEW
          ),
          onPressed: onClose,
          icon: Icon(Icons.close_rounded, size: 30, color: p.ink),
          style: IconButton.styleFrom(
            minimumSize: const Size(SaarthiSize.minTarget, SaarthiSize.minTarget),
            backgroundColor: p.card,
          ),
        ),
        const SizedBox(width: SaarthiSpace.md),
        Expanded(
          child: SaarthiWordmark(
            size: 28,
            label: pickLang(
              lang,
              en: 'Saarthi',
              ta: 'சாரதி',
              hi: 'सारथी',
              kn: 'ಸಾರಥಿ',
              te: 'సారథి',
              ml: 'സാരഥി',
            ),
          ),
        ),
      ],
    );
  }
}

/// Large interactive orb driven by the conversation [state] and live mic [level].
class VoiceSessionOrb extends StatefulWidget {
  const VoiceSessionOrb({
    super.key,
    required this.state,
    required this.lang,
    required this.level,
    required this.onTap,
  });

  final VoiceSessionState state;
  final AppLanguage lang;
  final ValueListenable<double> level;

  /// The stage the person should see: a closed mic never says "Listening".
  VoiceSessionStage get stage {
    if (state.transcribing) return VoiceSessionStage.understanding;
    if (state.stage != VoiceSessionStage.choosing) return state.stage;
    return state.isMicOpen ? VoiceSessionStage.listening : VoiceSessionStage.idle;
  }
  final VoidCallback onTap;

  @override
  State<VoiceSessionOrb> createState() => _VoiceSessionOrbState();
}

class _VoiceSessionOrbState extends State<VoiceSessionOrb> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(vsync: this, duration: SaarthiMotion.pulse);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _syncAnimation();
  }

  @override
  void didUpdateWidget(covariant VoiceSessionOrb oldWidget) {
    super.didUpdateWidget(oldWidget);
    _syncAnimation();
  }

  void _syncAnimation() {
    final reduced = SaarthiMotion.reduced(context);
    final active = widget.stage == VoiceSessionStage.listening ||
        widget.stage == VoiceSessionStage.speaking ||
        widget.stage == VoiceSessionStage.understanding ||
        widget.stage == VoiceSessionStage.launching;
    if (reduced || !active) {
      _pulse.stop();
    } else if (!_pulse.isAnimating) {
      _pulse.repeat();
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  String _stateLabel(AppLanguage lang) => switch (widget.stage) {
        VoiceSessionStage.listening => pickLang(
            lang,
            en: 'Listening…',
            ta: 'கேட்கிறேன்…',
            hi: 'सुन रही हूँ…',
            kn: 'ಕೇಳುತ್ತಿದ್ದೇನೆ…',
            te: 'వింటున్నాను…',
            ml: 'കേൾക്കുന്നു…',
          ),
        VoiceSessionStage.understanding => pickLang(
            lang,
            en: 'Understanding…',
            ta: 'புரிந்துகொள்கிறேன்…',
            hi: 'समझ रही हूँ…',
            kn: 'ಅರ್ಥಮಾಡಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ…',
            te: 'అర్థం చేసుకుంటున్నాను…',
            ml: 'മനസ്സിലാക്കുന്നു…',
          ),
        VoiceSessionStage.speaking => pickLang(
            lang,
            en: 'Speaking…',
            ta: 'பேசுகிறேன்…',
            hi: 'बोल रही हूँ…',
            kn: 'ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ…', // NEEDS NATIVE REVIEW
            te: 'మాట్లాడుతున్నాను…', // NEEDS NATIVE REVIEW
            ml: 'സംസാരിക്കുന്നു…', // NEEDS NATIVE REVIEW
          ),
        VoiceSessionStage.launching => pickLang(
            lang,
            en: 'Opening…',
            ta: 'திறக்கிறேன்…',
            hi: 'खोल रही हूँ…',
            kn: 'ತೆರೆಯುತ್ತಿದ್ದೇನೆ…', // NEEDS NATIVE REVIEW
            te: 'తెరుస్తున్నాను…', // NEEDS NATIVE REVIEW
            ml: 'തുറക്കുന്നു…', // NEEDS NATIVE REVIEW
          ),
        VoiceSessionStage.choosing => pickLang(
            lang,
            en: 'Listening…',
            ta: 'கேட்கிறேன்…',
            hi: 'सुन रही हूँ…',
            kn: 'ಕೇಳುತ್ತಿದ್ದೇನೆ…',
            te: 'వింటున్నాను…',
            ml: 'കേൾക്കുന്നു…',
          ),
        VoiceSessionStage.idle || VoiceSessionStage.ended => pickLang(
            lang,
            en: 'Tap to talk',
            ta: 'பேசத் தட்டவும்',
            hi: 'बोलने के लिए दबाएँ',
            kn: 'ಮಾತನಾಡಲು ಒತ್ತಿ', // NEEDS NATIVE REVIEW
            te: 'మాట్లాడటానికి నొక్కండి', // NEEDS NATIVE REVIEW
            ml: 'സംസാരിക്കാൻ ടാപ്പ് ചെയ്യൂ', // NEEDS NATIVE REVIEW
          ),
      };

  IconData _icon() => switch (widget.stage) {
        VoiceSessionStage.listening || VoiceSessionStage.choosing => Icons.mic_rounded,
        VoiceSessionStage.speaking => Icons.volume_up_rounded,
        VoiceSessionStage.understanding || VoiceSessionStage.launching => Icons.auto_awesome_rounded,
        VoiceSessionStage.idle || VoiceSessionStage.ended => Icons.mic_none_rounded,
      };

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final reduced = SaarthiMotion.reduced(context);
    final label = _stateLabel(widget.lang);
    final screenH = MediaQuery.sizeOf(context).height;
    final orbSize = screenH < 720 ? 168.0 : 212.0;

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Semantics(
          button: true,
          liveRegion: true,
          label: label,
          child: InkWell(
            key: const Key('voice_session_orb'),
            customBorder: const CircleBorder(),
            onTap: widget.onTap,
            child: SizedBox(
              width: orbSize,
              height: orbSize,
              child: AnimatedBuilder(
                animation: Listenable.merge([_pulse, widget.level]),
                builder: (context, _) {
                  final level = widget.stage == VoiceSessionStage.listening
                      ? widget.level.value.clamp(0.0, 1.0)
                      : 0.15;
                  return CustomPaint(
                    painter: OrbRingsPainter(
                      t: reduced ? 0.0 : _pulse.value,
                      level: level,
                      ring: p.accent,
                    ),
                    child: Center(
                      child: Container(
                        width: orbSize * 0.58,
                        height: orbSize * 0.58,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: widget.stage == VoiceSessionStage.ended || widget.stage == VoiceSessionStage.idle
                              ? p.card
                              : p.primary,
                          border: Border.all(color: p.primary, width: 2.5),
                          boxShadow: [
                            BoxShadow(color: p.accent.withValues(alpha: 0.4), blurRadius: 28),
                          ],
                        ),
                        child: Icon(
                          _icon(),
                          size: 62,
                          color: widget.stage == VoiceSessionStage.ended || widget.stage == VoiceSessionStage.idle
                              ? p.primary
                              : p.onPrimary,
                        ),
                      ),
                    ),
                  );
                },
              ),
            ),
          ),
        ),
        const SizedBox(height: SaarthiSpace.sm),
        Text(
          label,
          key: const Key('voice_session_orb_label'),
          textAlign: TextAlign.center,
          style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: p.ink),
        ),
      ],
    );
  }
}

/// Live caption while listening, or final heard text once captured.
class VoiceSessionCaption extends StatelessWidget {
  const VoiceSessionCaption({
    super.key,
    required this.listening,
    required this.lang,
    required this.finalCaption,
    required this.partial,
  });

  final bool listening;
  final AppLanguage lang;
  final String finalCaption;
  final ValueListenable<String> partial;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return ValueListenableBuilder<String>(
      valueListenable: partial,
      builder: (context, live, _) {
        final text = (listening && live.trim().isNotEmpty)
            ? live.trim()
            : finalCaption.trim();
        final hint = pickLang(
          lang,
          en: 'Say what you need in your language…',
          ta: 'உங்கள் மொழியில் சொல்லுங்கள்…',
          hi: 'अपनी भाषा में बोलिए…',
          kn: 'ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಹೇಳಿ…',
          te: 'మీ భాషలో చెప్పండి…',
          ml: 'നിങ്ങളുടെ ഭാഷയിൽ പറയൂ…',
        );
        return Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.md),
          decoration: softCard(p),
          child: Semantics(
            liveRegion: true,
            child: Text(
              text.isEmpty ? hint : '“$text”',
              key: const Key('voice_session_caption'),
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 20,
                fontWeight: text.isEmpty ? FontWeight.w500 : FontWeight.w700,
                color: text.isEmpty ? p.inkMuted : p.ink,
              ),
            ),
          ),
        );
      },
    );
  }
}

/// Large full-width answer buttons (>= 64 dp high) when Saarthi asks a question.
class VoiceSessionChoices extends StatelessWidget {
  const VoiceSessionChoices({super.key, required this.choices, required this.onPick});

  final List<String> choices;
  final void Function(int index, String label) onPick;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (var i = 0; i < choices.length && i < 3; i++) ...[
          FilledButton(
            key: Key('voice_session_choice_$i'),
            onPressed: () => onPick(i, choices[i]),
            style: FilledButton.styleFrom(
              minimumSize: const Size.fromHeight(64),
              backgroundColor: i == 0 ? p.primary : p.card,
              foregroundColor: i == 0 ? p.onPrimary : p.ink,
              side: i == 0 ? null : BorderSide(color: p.primary, width: 1.5),
              padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.md),
            ),
            // The style sits on the Text: a button textStyle would drop the app's language fonts.
            child: Text(
              choices[i],
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
            ),
          ),
          const SizedBox(height: SaarthiSpace.sm),
        ],
      ],
    );
  }
}

/// Offline notice and quick-guide cards shown on the voice screen when internet is unavailable.
class VoiceSessionOfflinePanel extends StatelessWidget {
  const VoiceSessionOfflinePanel({super.key, required this.lang, required this.onSelect});

  final AppLanguage lang;
  final ValueChanged<String> onSelect;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final cards = <({String title, String prompt, IconData icon})>[
      (
        title: pickLang(lang, en: 'Open Settings', ta: 'Settings திறக்கவும்', hi: 'Settings खोलें', kn: 'Settings ತೆರೆಯಿರಿ', te: 'Settings తెరవండి', ml: 'Settings തുറക്കുക'),
        prompt: 'Open Settings',
        icon: Icons.settings_outlined,
      ),
      (
        title: pickLang(lang, en: 'Open WhatsApp', ta: 'WhatsApp திறக்கவும்', hi: 'WhatsApp खोलें', kn: 'WhatsApp ತೆರೆಯಿರಿ', te: 'WhatsApp తెరవండి', ml: 'WhatsApp തുറക്കുക'),
        prompt: 'Open WhatsApp',
        icon: Icons.chat_outlined,
      ),
      (
        title: pickLang(lang, en: 'Open YouTube', ta: 'YouTube திறக்கவும்', hi: 'YouTube खोलें', kn: 'YouTube ತೆರೆಯಿರಿ', te: 'YouTube తెరవండి', ml: 'YouTube തുറക്കുക'),
        prompt: 'Open YouTube',
        icon: Icons.play_circle_outline,
      ),
      (
        title: pickLang(lang, en: 'Open Chrome', ta: 'Chrome திறக்கவும்', hi: 'Chrome खोलें', kn: 'Chrome ತೆರೆಯಿರಿ', te: 'Chrome తెరవండి', ml: 'Chrome തുറക്കുക'),
        prompt: 'Open Chrome',
        icon: Icons.public_outlined,
      ),
      (
        title: pickLang(lang, en: 'Open Camera', ta: 'Camera திறக்கவும்', hi: 'Camera खोलें', kn: 'Camera ತೆರೆಯಿರಿ', te: 'Camera తెరవండి', ml: 'Camera തുറക്കുക'),
        prompt: 'Open Camera',
        icon: Icons.camera_alt_outlined,
      ),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          key: const Key('offline_banner'),
          padding: const EdgeInsets.all(SaarthiSpace.md),
          decoration: BoxDecoration(
            color: p.surface,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: p.primary),
          ),
          child: Row(
            children: [
              Icon(Icons.wifi_off_rounded, color: p.primary, size: 28),
              const SizedBox(width: SaarthiSpace.sm),
              Expanded(
                child: Text(
                  voiceOffline(lang),
                  style: TextStyle(fontSize: SaarthiType.body, fontWeight: FontWeight.w600, color: p.ink),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: SaarthiSpace.md),
        for (var i = 0; i < cards.length; i++)
          Padding(
            padding: const EdgeInsets.only(bottom: SaarthiSpace.sm),
            child: OutlinedButton.icon(
              key: Key('offline_plan_card_$i'),
              onPressed: () => onSelect(cards[i].prompt),
              icon: Icon(cards[i].icon, size: 24),
              label: Text(cards[i].title, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
              style: OutlinedButton.styleFrom(
                minimumSize: const Size.fromHeight(60),
                alignment: Alignment.centerLeft,
              ),
            ),
          ),
      ],
    );
  }
}

/// Three expanding amber rings; their reach grows with the live level.
class OrbRingsPainter extends CustomPainter {
  OrbRingsPainter({required this.t, required this.level, required this.ring});

  final double t;
  final double level;
  final Color ring;

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    const inner = 64.0;
    final reach = (size.shortestSide / 2 - inner) * (0.55 + 0.45 * level);
    for (var i = 0; i < 3; i++) {
      final phase = (t + i / 3) % 1.0;
      final r = inner + reach * (t == 0 ? (i + 1) / 3 : phase);
      final alpha = t == 0 ? 0.25 / (i + 1) : (1 - phase) * 0.45;
      canvas.drawCircle(
        c,
        r,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 4
          ..color = ring.withValues(alpha: alpha),
      );
    }
  }

  @override
  bool shouldRepaint(OrbRingsPainter old) => old.t != t || old.level != level || old.ring != ring;
}

/// Saarthi's latest words, in large text.
class VoiceSessionPrompt extends StatelessWidget {
  const VoiceSessionPrompt({super.key, required this.lang, required this.text});

  final AppLanguage lang;
  final String text;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Semantics(
      liveRegion: true,
      child: Text(
        text.isNotEmpty
            ? text
            : pickLang(
                lang,
                en: 'How can I help you?',
                ta: 'நான் என்ன உதவி செய்யட்டும்?',
                hi: 'मैं आपकी क्या मदद कर सकती हूँ?',
                kn: 'ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?', // NEEDS NATIVE REVIEW
                te: 'నేను మీకు ఎలా సహాయం చేయగలను?', // NEEDS NATIVE REVIEW
                ml: 'ഞാൻ നിങ്ങളെ എങ്ങനെ സഹായിക്കാം?', // NEEDS NATIVE REVIEW
              ),
        key: const Key('voice_session_prompt'),
        textAlign: TextAlign.center,
        style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700, height: 1.3, color: p.ink),
      ),
    );
  }
}

/// Opens the permission that stopped a guide from starting.
class VoiceSessionPermissionButton extends StatelessWidget {
  const VoiceSessionPermissionButton({super.key, required this.lang, required this.onTap});

  final AppLanguage lang;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => FilledButton.icon(
        key: const Key('voice_session_permission_btn'),
        onPressed: onTap,
        icon: const Icon(Icons.settings_outlined),
        style: FilledButton.styleFrom(
          minimumSize: const Size.fromHeight(64),
        ),
        label: Text(
          pickLang(
            lang,
            en: 'Enable permission',
            ta: 'அனுமதி இயக்கவும்',
            hi: 'अनुमति चालू करें',
            kn: 'ಅನುಮತಿ ಆನ್ ಮಾಡಿ', // NEEDS NATIVE REVIEW
            te: 'అనుమతి ఆన్ చేయండి', // NEEDS NATIVE REVIEW
            ml: 'അനുമതി ഓൺ ചെയ്യൂ', // NEEDS NATIVE REVIEW
          ),
          style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w700),
        ),
      );
}

/// "Type instead": a small link that turns into a text field.
class VoiceSessionTypeBox extends StatelessWidget {
  const VoiceSessionTypeBox({
    super.key,
    required this.lang,
    required this.open,
    required this.controller,
    required this.onToggle,
    required this.onSubmit,
  });

  final AppLanguage lang;
  final bool open;
  final TextEditingController controller;
  final VoidCallback onToggle;
  final VoidCallback onSubmit;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    if (!open) {
      return Center(
        child: TextButton.icon(
          key: const Key('voice_session_type_toggle'),
          onPressed: onToggle,
          icon: const Icon(Icons.keyboard_rounded),
          style: TextButton.styleFrom(minimumSize: const Size(140, SaarthiSize.minTarget)),
          label: Text(
            pickLang(
              lang,
              en: 'Type instead',
              ta: 'தட்டச்சு செய்கிறேன்',
              hi: 'लिखकर बताएँ',
              kn: 'ಬದಲು ಟೈಪ್ ಮಾಡಿ', // NEEDS NATIVE REVIEW
              te: 'బదులుగా టైప్ చేయండి', // NEEDS NATIVE REVIEW
              ml: 'പകരം ടൈപ്പ് ചെയ്യൂ', // NEEDS NATIVE REVIEW
            ),
            style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
          ),
        ),
      );
    }
    return Row(
      children: [
        Expanded(
          child: TextField(
            key: const Key('voice_session_type_field'),
            controller: controller,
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
              filled: true,
              fillColor: p.surface,
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(24),
                borderSide: BorderSide(color: p.outline),
              ),
            ),
          ),
        ),
        const SizedBox(width: SaarthiSpace.sm),
        IconButton.filled(
          key: const Key('voice_session_type_send'),
          tooltip: pickLang(lang, en: 'Send', ta: 'அனுப்பு', hi: 'भेजें', kn: 'ಕಳುಹಿಸಿ', te: 'పంపండి', ml: 'അയക്കുക'),
          onPressed: onSubmit,
          icon: const Icon(Icons.send_rounded),
          style: IconButton.styleFrom(
            minimumSize: const Size(SaarthiSize.minTarget, SaarthiSize.minTarget),
            backgroundColor: p.primary,
            foregroundColor: p.onPrimary,
          ),
        ),
      ],
    );
  }
}
