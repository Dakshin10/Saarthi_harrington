import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_flower.dart';
import '../../core/saarthi_glass.dart';
import '../../core/saarthi_ui.dart';
import 'voice_session_copy.dart';
import 'voice_session_types.dart';

/// Wordmark and tagline on the left, Close (X) on the right.
class VoiceSessionTopBar extends StatelessWidget {
  const VoiceSessionTopBar({super.key, required this.lang, required this.onClose});

  final AppLanguage lang;
  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) => Row(
        children: [
          Expanded(child: SaarthiWordmark(label: saarthiName(lang), tagline: saarthiTagline(lang))),
          const SizedBox(width: SaarthiSpace.md),
          SaarthiRoundButton(
            key: const Key('voice_session_close'),
            icon: Icons.close_rounded,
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
          ),
        ],
      );
}

/// The stage the person should see: a closed mic never says "Listening".
VoiceSessionStage visibleVoiceStage(VoiceSessionState state) {
  if (state.transcribing) return VoiceSessionStage.understanding;
  if (state.stage != VoiceSessionStage.choosing) return state.stage;
  return state.isMicOpen ? VoiceSessionStage.listening : VoiceSessionStage.idle;
}

/// What the voice screen is doing, in a few words.
String voiceStageLabel(VoiceSessionStage stage, AppLanguage lang) => switch (stage) {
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

/// "Listening…", "Understanding…", "Speaking…" in a pill with a live waveform. While a question
/// waits for a spoken answer it says so.
class VoiceStatusPill extends StatelessWidget {
  const VoiceStatusPill({super.key, required this.state, required this.lang});

  final VoiceSessionState state;
  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    final stage = visibleVoiceStage(state);
    final moving = stage == VoiceSessionStage.listening || stage == VoiceSessionStage.speaking;
    final answering = state.choices.isNotEmpty && state.isMicOpen;
    // The flower already reads this to a screen reader.
    return ExcludeSemantics(
      child: SaarthiStatusPill(
        active: moving,
        child: Text(
          answering ? _stillListening(lang) : voiceStageLabel(stage, lang),
          key: const Key('voice_session_orb_label'),
          style: saarthiStatusStyle(SaarthiPalette.of(context)),
        ),
      ),
    );
  }

  static String _stillListening(AppLanguage lang) => pickLang(
        lang,
        en: 'Still listening… You can say your answer.',
        ta: 'கேட்டுக்கொண்டிருக்கிறேன்… பதிலைச் சொல்லலாம்.',
        hi: 'अभी सुन रही हूँ… आप जवाब बोल सकते हैं।',
        kn: 'ಇನ್ನೂ ಕೇಳುತ್ತಿದ್ದೇನೆ… ಉತ್ತರ ಹೇಳಬಹುದು.', // NEEDS NATIVE REVIEW
        te: 'ఇంకా వింటున్నాను… సమాధానం చెప్పవచ్చు.', // NEEDS NATIVE REVIEW
        ml: 'ഇപ്പോഴും കേൾക്കുന്നു… ഉത്തരം പറയാം.', // NEEDS NATIVE REVIEW
      );
}

/// The flower: it shows what Saarthi is doing, follows the voice through [level], and works as the
/// microphone button.
class VoiceSessionOrb extends StatelessWidget {
  const VoiceSessionOrb({
    super.key,
    required this.state,
    required this.lang,
    required this.level,
    required this.onTap,
    this.size = 132,
  });

  final VoiceSessionState state;
  final AppLanguage lang;
  final ValueListenable<double> level;
  final VoidCallback onTap;
  final double size;

  BloomMood get _mood => switch (visibleVoiceStage(state)) {
        VoiceSessionStage.listening || VoiceSessionStage.choosing => BloomMood.listening,
        VoiceSessionStage.understanding || VoiceSessionStage.launching => BloomMood.thinking,
        VoiceSessionStage.speaking => BloomMood.speaking,
        VoiceSessionStage.idle || VoiceSessionStage.ended => BloomMood.idle,
      };

  @override
  Widget build(BuildContext context) => Semantics(
        button: true,
        liveRegion: true,
        label: voiceStageLabel(visibleVoiceStage(state), lang),
        child: InkResponse(
          key: const Key('voice_session_orb'),
          radius: size * 0.7,
          onTap: onTap,
          child: Padding(
            // Room for the rings above and below the flower.
            padding: EdgeInsets.fromLTRB(size * 0.2, size * 0.2, size * 0.2, size * 0.3),
            child: SaarthiBloom(size: size, mood: _mood, level: level, assemble: false),
          ),
        ),
      );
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
    final glass = SaarthiGlass.of(context);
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
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: SaarthiSpace.lg),
          decoration: glass.paneBox(radius: 22, colors: glass.bubble),
          child: Semantics(
            liveRegion: true,
            child: Text(
              text.isEmpty ? hint : text,
              key: const Key('voice_session_caption'),
              style: TextStyle(fontSize: 20, height: 1.35, color: text.isEmpty ? p.inkMuted : p.ink),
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

  static const _label = TextStyle(fontSize: 20, fontWeight: FontWeight.w700);
  static const _size = Size.fromHeight(64);
  static const _inset = EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.md);

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var i = 0; i < choices.length && i < 3; i++) ...[
            if (i > 0) const SizedBox(height: SaarthiSpace.md),
            _button(context, i),
          ],
        ],
      );

  Widget _button(BuildContext context, int i) {
    final key = Key('voice_session_choice_$i');
    void pick() => onPick(i, choices[i]);
    // The style sits on the Text: a button textStyle would drop the app's language fonts.
    final label = Text(choices[i], textAlign: TextAlign.center, style: _label);
    if (i == 0) {
      return FilledButton(
        key: key,
        onPressed: pick,
        style: FilledButton.styleFrom(minimumSize: _size, padding: _inset),
        child: label,
      );
    }
    return OutlinedButton(
      key: key,
      onPressed: pick,
      style: OutlinedButton.styleFrom(
        minimumSize: _size,
        padding: _inset,
        foregroundColor: SaarthiPalette.of(context).ink,
      ),
      child: label,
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
          decoration: SaarthiGlass.of(context).paneBox(edge: p.primary),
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

/// Saarthi's latest words, in large text.
class VoiceSessionPrompt extends StatelessWidget {
  const VoiceSessionPrompt({super.key, required this.lang, required this.text, this.textAlign = TextAlign.start});

  final AppLanguage lang;
  final String text;
  final TextAlign textAlign;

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
        textAlign: textAlign,
        style: TextStyle(fontSize: 24, fontWeight: FontWeight.w700, height: 1.3, color: p.ink),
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
