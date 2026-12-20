import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/app_language.dart';
import '../../../core/design_tokens.dart';
import '../../../core/saarthi_ui.dart';
import '../../../core/settings_store.dart';
import 'welcome_copy.dart';
import 'welcome_machine.dart';

/// The big question at the top of each screen. A header for screen readers.
class StepQuestion extends StatelessWidget {
  const StepQuestion(this.text, {super.key, this.hint});

  final String text;
  final String? hint;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(
            text,
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 28, fontWeight: FontWeight.w700, height: 1.25, color: p.ink),
          ),
        ),
        if (hint != null) ...[
          const SizedBox(height: SaarthiSpace.sm),
          Text(hint!, textAlign: TextAlign.center, style: TextStyle(fontSize: SaarthiType.body, height: 1.4, color: p.inkMuted)),
        ],
      ],
    );
  }
}

/// A large, selectable card: radio semantics, a 72 dp minimum height, optional trailing action.
class ChoiceCard extends StatelessWidget {
  const ChoiceCard({
    super.key,
    required this.title,
    required this.selected,
    required this.onTap,
    this.subtitle,
    this.leading,
    this.trailing,
  });

  final String title;
  final String? subtitle;
  final Widget? leading;
  final Widget? trailing;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final fg = selected ? p.onPrimary : p.ink;
    return Semantics(
      selected: selected,
      inMutuallyExclusiveGroup: true,
      button: true,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 220),
        decoration: BoxDecoration(
          color: selected ? p.primary : p.card,
          borderRadius: BorderRadius.circular(SaarthiRadius.card),
          boxShadow: [
            BoxShadow(
              color: p.primary.withValues(alpha: selected ? 0.28 : 0.08),
              blurRadius: selected ? 18 : 10,
              offset: const Offset(0, 6),
            ),
          ],
        ),
        child: Material(
          type: MaterialType.transparency,
          child: InkWell(
            borderRadius: BorderRadius.circular(SaarthiRadius.card),
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 72),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.md),
                child: Row(
                  children: [
                    if (leading != null) ...[
                      IconTheme(data: IconThemeData(color: fg, size: 32), child: leading!),
                      const SizedBox(width: SaarthiSpace.md),
                    ],
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(title, style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: fg)),
                          if (subtitle != null)
                            Text(subtitle!, style: TextStyle(fontSize: 17, color: fg.withValues(alpha: 0.85))),
                        ],
                      ),
                    ),
                    if (trailing != null) IconTheme(data: IconThemeData(color: fg, size: 30), child: trailing!),
                    if (trailing == null && selected) Icon(Icons.check_circle_rounded, color: fg, size: 30),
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

/// 1. Speaking language.
class LanguageStep extends StatelessWidget {
  const LanguageStep({super.key, required this.lang, required this.onPick});

  final AppLanguage lang;
  final ValueChanged<AppLanguage> onPick;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          StepQuestion(WelcomeCopy.languageTitle.of(lang), hint: WelcomeCopy.languageHint.of(lang)),
          const SizedBox(height: SaarthiSpace.xl),
          LanguageSelectorSection(selected: lang, showTitle: false, onChanged: onPick),
        ],
      );
}

/// 3. "What should I call you?": the mic, the status line and the typed fallback.
class NameStep extends StatelessWidget {
  const NameStep({
    super.key,
    required this.lang,
    required this.listening,
    required this.speaking,
    required this.typing,
    required this.error,
    required this.controller,
    required this.onMic,
    required this.onType,
    required this.onSubmitTyped,
  });

  final AppLanguage lang;
  final bool listening, speaking, typing;
  final String? error;
  final TextEditingController controller;
  final VoidCallback onMic, onType, onSubmitTyped;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final micLabel = listening ? WelcomeCopy.stopListening.of(lang) : WelcomeCopy.tapToSay.of(lang);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        StepQuestion(WelcomeCopy.greeting.of(lang)),
        const SizedBox(height: SaarthiSpace.xl),
        if (!typing) ...[
          Center(
            child: Semantics(
              button: true,
              enabled: !speaking,
              label: micLabel,
              child: ExcludeSemantics(
                child: Material(
                  key: const Key('welcome_mic'),
                  color: speaking ? p.card : p.primary,
                  shape: const CircleBorder(),
                  elevation: listening ? 8 : 3,
                  child: InkWell(
                    customBorder: const CircleBorder(),
                    onTap: speaking ? null : onMic,
                    child: SizedBox.square(
                      dimension: 104,
                      child: Icon(
                        listening ? Icons.stop_rounded : Icons.mic_rounded,
                        size: 52,
                        color: speaking ? p.inkMuted : p.onPrimary,
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: SaarthiSpace.md),
          Text(
            speaking
                ? WelcomeCopy.speaking.of(lang)
                : listening
                    ? WelcomeCopy.listening.of(lang)
                    : WelcomeCopy.tapToSay.of(lang),
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 20, color: p.ink, fontWeight: FontWeight.w600),
          ),
        ],
        if (error != null) ...[
          const SizedBox(height: SaarthiSpace.md),
          Semantics(
            liveRegion: true,
            child: Text(
              error!,
              key: const Key('welcome_name_error'),
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: SaarthiType.body, color: Theme.of(context).colorScheme.error, height: 1.4),
            ),
          ),
        ],
        const SizedBox(height: SaarthiSpace.lg),
        if (typing) ...[
          TextField(
            key: const Key('welcome_name_field'),
            controller: controller,
            autofocus: true,
            style: const TextStyle(fontSize: 24),
            textCapitalization: TextCapitalization.words,
            textInputAction: TextInputAction.done,
            maxLength: kMaxNameLength,
            onSubmitted: (_) => onSubmitTyped(),
            decoration: InputDecoration(counterText: '', labelText: WelcomeCopy.nameLabel.of(lang)),
          ),
          const SizedBox(height: SaarthiSpace.md),
          FilledButton(
            key: const Key('welcome_save_name'),
            onPressed: onSubmitTyped,
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(64), textStyle: kBigButtonText),
            child: Text(WelcomeCopy.saveName.of(lang)),
          ),
        ] else
          OutlinedButton.icon(
            key: const Key('welcome_type_name'),
            onPressed: listening ? null : onType,
            icon: const Icon(Icons.keyboard_rounded),
            style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(60), textStyle: const TextStyle(fontSize: 19)),
            label: Text(WelcomeCopy.typeInstead.of(lang)),
          ),
      ],
    );
  }
}

/// 3b. "Did I get your name right?" with the heard name revealed.
class NameConfirmStep extends StatelessWidget {
  const NameConfirmStep({
    super.key,
    required this.lang,
    required this.name,
    required this.onYes,
    required this.onEdit,
    required this.onAgain,
  });

  final AppLanguage lang;
  final String name;
  final VoidCallback onYes, onEdit, onAgain;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        StepQuestion(WelcomeCopy.confirmQuestion.of(lang)),
        const SizedBox(height: SaarthiSpace.xl),
        RevealedName(name),
        const SizedBox(height: SaarthiSpace.xxl),
        FilledButton.icon(
          key: const Key('welcome_name_yes'),
          onPressed: onYes,
          icon: const Icon(Icons.check_rounded, size: 28),
          style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(68), textStyle: kBigButtonText),
          label: Text(WelcomeCopy.yesRight.of(lang)),
        ),
        const SizedBox(height: SaarthiSpace.md),
        OutlinedButton.icon(
          key: const Key('welcome_name_edit'),
          onPressed: onEdit,
          icon: const Icon(Icons.edit_rounded, size: 26),
          style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(64), textStyle: kBigButtonText),
          label: Text(WelcomeCopy.editName.of(lang)),
        ),
        const SizedBox(height: SaarthiSpace.sm),
        TextButton.icon(
          key: const Key('welcome_name_again'),
          onPressed: onAgain,
          icon: const Icon(Icons.mic_rounded),
          style: TextButton.styleFrom(minimumSize: const Size.fromHeight(56), textStyle: const TextStyle(fontSize: 19)),
          label: Text(WelcomeCopy.sayAgain.of(lang)),
        ),
      ],
    );
  }
}

/// The heard name, revealed left to right with a soft warm sweep.
class RevealedName extends StatelessWidget {
  const RevealedName(this.name, {super.key});

  final String name;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final still = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    final text = Text(
      name,
      key: const Key('welcome_heard_name'),
      textAlign: TextAlign.center,
      style: TextStyle(
        fontFamily: kSerifFamily,
        fontFamilyFallback: kSerifFallback,
        fontSize: 44,
        fontWeight: FontWeight.w700,
        color: p.ink,
        height: 1.2,
      ),
    );
    if (still) return text;
    return TweenAnimationBuilder<double>(
      key: ValueKey(name),
      tween: Tween(begin: 0, end: 1),
      duration: const Duration(milliseconds: 1100),
      curve: Curves.easeOutCubic,
      builder: (context, v, child) => Opacity(
        opacity: v.clamp(0, 1),
        child: Transform.translate(
          offset: Offset(0, 14 * (1 - v)),
          child: ShaderMask(
            blendMode: BlendMode.dstIn,
            shaderCallback: (rect) => LinearGradient(
              colors: const [Colors.white, Colors.white, Colors.transparent],
              stops: [0, v, (v + 0.15).clamp(0, 1)],
            ).createShader(rect),
            child: child,
          ),
        ),
      ),
      child: text,
    );
  }
}

/// Optional age, spoken by voice or typed with the number pad.
class AgeStep extends StatelessWidget {
  const AgeStep({
    super.key,
    required this.lang,
    required this.controller,
    required this.invalid,
    required this.onSubmit,
    this.listening = false,
    this.speaking = false,
    this.voiceError,
    this.onMic,
  });

  final AppLanguage lang;
  final TextEditingController controller;
  final bool invalid;
  final VoidCallback onSubmit;
  final bool listening;
  final bool speaking;
  final String? voiceError;
  final VoidCallback? onMic;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final micLabel = listening ? WelcomeCopy.stopListening.of(lang) : WelcomeCopy.tapToSayAge.of(lang);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        StepQuestion(WelcomeCopy.ageQuestion.of(lang), hint: WelcomeCopy.ageHint.of(lang)),
        const SizedBox(height: SaarthiSpace.lg),
        if (onMic != null) ...[
          Center(
            child: Semantics(
              button: true,
              enabled: !speaking,
              label: micLabel,
              child: ExcludeSemantics(
                child: Material(
                  key: const Key('welcome_age_mic'),
                  color: speaking ? p.card : p.primary,
                  shape: const CircleBorder(),
                  elevation: listening ? 8 : 3,
                  child: InkWell(
                    customBorder: const CircleBorder(),
                    onTap: speaking ? null : onMic,
                    child: SizedBox.square(
                      dimension: 88,
                      child: Icon(
                        listening ? Icons.stop_rounded : Icons.mic_rounded,
                        size: 44,
                        color: speaking ? p.inkMuted : p.onPrimary,
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: SaarthiSpace.sm),
          Text(
            speaking
                ? WelcomeCopy.speaking.of(lang)
                : listening
                    ? WelcomeCopy.listening.of(lang)
                    : WelcomeCopy.tapToSayAge.of(lang),
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 18, color: p.ink, fontWeight: FontWeight.w600),
          ),
          if (voiceError != null) ...[
            const SizedBox(height: SaarthiSpace.sm),
            Semantics(
              liveRegion: true,
              child: Text(
                voiceError!,
                key: const Key('welcome_age_voice_error'),
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: SaarthiType.body, color: Theme.of(context).colorScheme.error, height: 1.4),
              ),
            ),
          ],
          const SizedBox(height: SaarthiSpace.lg),
        ],
        TextField(
          key: const Key('welcome_age_field'),
          controller: controller,
          textAlign: TextAlign.center,
          style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w700),
          keyboardType: TextInputType.number,
          inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(3)],
          onSubmitted: (_) => onSubmit(),
          decoration: InputDecoration(
            labelText: WelcomeCopy.ageLabel.of(lang),
            errorText: invalid ? WelcomeCopy.ageInvalid.of(lang) : null,
            errorMaxLines: 3,
          ),
        ),
      ],
    );
  }
}

/// 4. Female or male voice; tapping a card picks it and plays a preview.
class VoiceStep extends StatelessWidget {
  const VoiceStep({super.key, required this.lang, required this.voice, required this.onPick});

  final AppLanguage lang;
  final String voice;
  final ValueChanged<String> onPick;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          StepQuestion(WelcomeCopy.voiceQuestion.of(lang), hint: WelcomeCopy.voiceHint.of(lang)),
          const SizedBox(height: SaarthiSpace.xl),
          for (final v in SaarthiSettings.voices) ...[
            ChoiceCard(
              key: Key('welcome_voice_$v'),
              title: voiceLabel(v, lang),
              subtitle: WelcomeCopy.playPreview.of(lang),
              leading: Icon(v == 'son' ? Icons.face_rounded : Icons.face_3_rounded),
              trailing: const Icon(Icons.play_circle_fill_rounded),
              selected: voice == v,
              onTap: () => onPick(v),
            ),
            const SizedBox(height: SaarthiSpace.md),
          ],
        ],
      );
}

/// 5. Slow, medium or fast; tapping a card picks it and plays a sample at that speed.
class SpeedStep extends StatelessWidget {
  const SpeedStep({super.key, required this.lang, required this.pace, required this.onPick});

  final AppLanguage lang;
  final SpeechPace pace;
  final ValueChanged<SpeechPace> onPick;

  static const _icons = {
    SpeechPace.slow: Icons.directions_walk_rounded,
    SpeechPace.medium: Icons.record_voice_over_rounded,
    SpeechPace.fast: Icons.speed_rounded,
  };

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          StepQuestion(WelcomeCopy.speedQuestion.of(lang)),
          const SizedBox(height: SaarthiSpace.xl),
          for (final sp in SpeechPace.values) ...[
            ChoiceCard(
              key: Key('welcome_pace_${sp.name}'),
              title: paceLabel(sp, lang),
              subtitle: paceHint(sp, lang),
              leading: Icon(_icons[sp]),
              trailing: Icon(pace == sp ? Icons.volume_up_rounded : Icons.play_circle_outline_rounded),
              selected: pace == sp,
              onTap: () => onPick(sp),
            ),
            const SizedBox(height: SaarthiSpace.md),
          ],
        ],
      );
}

/// 6. App language: "same as speaking language" first, then every app language.
class UiLanguageStep extends StatelessWidget {
  const UiLanguageStep({super.key, required this.lang, required this.draft, required this.onSame, required this.onPick});

  final AppLanguage lang;
  final WelcomeDraft draft;
  final VoidCallback onSame;
  final ValueChanged<AppLanguage> onPick;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          StepQuestion(
            WelcomeCopy.uiQuestion.of(lang),
            hint: fill(WelcomeCopy.uiExplain.of(lang), {'lang': draft.conversation.nativeName}),
          ),
          const SizedBox(height: SaarthiSpace.xl),
          ChoiceCard(
            key: const Key('welcome_ui_same'),
            title: WelcomeCopy.sameAsSpeaking.of(lang),
            subtitle: draft.conversation.nativeName,
            leading: const Icon(Icons.link_rounded),
            selected: draft.uiSameAsConversation,
            onTap: onSame,
          ),
          const SizedBox(height: SaarthiSpace.md),
          for (final l in AppLanguage.values) ...[
            ChoiceCard(
              key: Key('welcome_ui_${l.code}'),
              title: l.nativeName,
              leading: const Icon(Icons.translate_rounded),
              selected: !draft.uiSameAsConversation && draft.uiLanguage == l,
              onTap: () => onPick(l),
            ),
            const SizedBox(height: SaarthiSpace.sm),
          ],
        ],
      );
}

/// 7. The summary card, each row with its own Edit.
class SummaryStep extends StatelessWidget {
  const SummaryStep({super.key, required this.lang, required this.draft, required this.onEdit});

  final AppLanguage lang;
  final WelcomeDraft draft;
  final ValueChanged<WelcomeStage> onEdit;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final rows = <(WelcomeStage, Tr, String)>[
      (WelcomeStage.name, WelcomeCopy.rowName, draft.name),
      (WelcomeStage.age, WelcomeCopy.rowAge, draft.age?.toString() ?? WelcomeCopy.notGiven.of(lang)),
      (WelcomeStage.language, WelcomeCopy.rowSpeaking, draft.conversation.nativeName),
      (WelcomeStage.uiLanguage, WelcomeCopy.rowApp, draft.resolvedUi.nativeName),
      (WelcomeStage.voice, WelcomeCopy.rowVoice, voiceLabel(draft.voice, lang)),
      (WelcomeStage.speed, WelcomeCopy.rowSpeed, paceLabel(draft.pace, lang)),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        StepQuestion(fill(WelcomeCopy.summaryTitle.of(lang), {'name': draft.name})),
        const SizedBox(height: SaarthiSpace.lg),
        Container(
          key: const Key('welcome_summary_card'),
          decoration: softCard(p),
          padding: const EdgeInsets.symmetric(vertical: SaarthiSpace.sm),
          child: Column(
            children: [
              for (final (stage, label, value) in rows)
                _SummaryRow(
                  stage: stage,
                  label: label.of(lang),
                  value: value,
                  editLabel: WelcomeCopy.edit.of(lang),
                  editA11y: fill(WelcomeCopy.editA11y.of(lang), {'item': label.of(lang)}),
                  onEdit: () => onEdit(stage),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _SummaryRow extends StatelessWidget {
  const _SummaryRow({
    required this.stage,
    required this.label,
    required this.value,
    required this.editLabel,
    required this.editA11y,
    required this.onEdit,
  });

  final WelcomeStage stage;
  final String label, value, editLabel, editA11y;
  final VoidCallback onEdit;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.xs),
      child: Row(
        children: [
          Expanded(
            child: MergeSemantics(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(label, style: TextStyle(fontSize: 16, color: p.inkMuted)),
                  Text(value, style: TextStyle(fontSize: 21, fontWeight: FontWeight.w700, color: p.ink)),
                ],
              ),
            ),
          ),
          Semantics(
            button: true,
            label: editA11y,
            child: ExcludeSemantics(
              child: TextButton(
                key: Key('welcome_edit_${stage.name}'),
                onPressed: onEdit,
                style: TextButton.styleFrom(minimumSize: const Size(72, 56), textStyle: const TextStyle(fontSize: 18)),
                child: Text(editLabel),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

String voiceLabel(String voice, AppLanguage lang) =>
    voice == 'son' ? WelcomeCopy.male.of(lang) : WelcomeCopy.female.of(lang);

String paceLabel(SpeechPace pace, AppLanguage lang) => switch (pace) {
      SpeechPace.slow => WelcomeCopy.slow.of(lang),
      SpeechPace.medium => WelcomeCopy.medium.of(lang),
      SpeechPace.fast => WelcomeCopy.fast.of(lang),
    };

String paceHint(SpeechPace pace, AppLanguage lang) => switch (pace) {
      SpeechPace.slow => WelcomeCopy.slowHint.of(lang),
      SpeechPace.medium => WelcomeCopy.mediumHint.of(lang),
      SpeechPace.fast => WelcomeCopy.fastHint.of(lang),
    };
