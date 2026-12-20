import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_flower.dart';
import '../../core/saarthi_glass.dart';
import '../../core/saarthi_ui.dart';
import '../../core/step_checklist.dart';
import '../voice_session/action_plan.dart';
import '../voice_session/voice_confirm_card.dart';
import '../voice_session/voice_session_driver.dart';
import '../voice_session/voice_session_types.dart';
import '../voice_session/voice_session_widgets.dart';
import 'action_mode_widgets.dart';

/// One request and Saarthi's answer to it.
class ConversationTurn {
  ConversationTurn(this.said, [this.reply = '']);

  final String said;
  String reply;
}

/// The turns of the open conversation, built from the voice session as it changes. The session
/// itself keeps only the latest words; this keeps the earlier ones so they can be scrolled back to.
class ConversationTranscript {
  final List<ConversationTurn> turns = [];
  String _caption = '';
  String _prompt = '';

  /// Folds in the latest state. Returns true when a turn was added or an answer changed.
  bool update(VoiceSessionState vs) {
    final caption = vs.userCaption.trim();
    final prompt = vs.promptText.trim();
    var changed = false;
    if (caption.isNotEmpty && caption != _caption) {
      final first = turns.isEmpty;
      _caption = caption;
      turns.add(ConversationTurn(caption));
      changed = true;
      // The answer on screen still belongs to the previous request until a new one arrives.
      if (!first) _prompt = prompt;
    }
    if (prompt.isNotEmpty && prompt != _prompt) {
      _prompt = prompt;
      if (turns.isEmpty) turns.add(ConversationTurn(''));
      turns.last.reply = prompt;
      changed = true;
    }
    return changed;
  }

  ConversationTurn? get current => turns.isEmpty ? null : turns.last;
  Iterable<ConversationTurn> get earlier => turns.take(turns.isEmpty ? 0 : turns.length - 1);
}

/// The conversation: what the user said (and what Saarthi understood), Saarthi's answers, and what
/// Saarthi is about to do in Guide or Action mode. Earlier turns stay above, reachable by scrolling.
class HomeConversation extends StatefulWidget {
  const HomeConversation({
    super.key,
    required this.lang,
    required this.voice,
    required this.partial,
    required this.onOfflineGuide,
    required this.onFixPermission,
    this.onEditRequest,
  });

  final AppLanguage lang;
  final VoiceSessionDriver voice;

  /// The words heard so far, while the user is still talking.
  final ValueListenable<String> partial;
  final ValueChanged<String> onOfflineGuide;
  final VoidCallback onFixPermission;

  /// Opens the keyboard with what Saarthi heard, so the user can correct it.
  final ValueChanged<String>? onEditRequest;

  @override
  State<HomeConversation> createState() => _HomeConversationState();
}

class _HomeConversationState extends State<HomeConversation> {
  final ScrollController _scroll = ScrollController();
  final ConversationTranscript _transcript = ConversationTranscript();
  (int, VoiceSessionStage, bool)? _lastShape;

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  /// Keeps the newest words in view when a turn, an answer or the stage changes.
  void _followNewest(VoiceSessionState vs, bool transcriptChanged) {
    final shape = (vs.turnId, vs.stage, vs.choices.isNotEmpty);
    if (!transcriptChanged && shape == _lastShape) return;
    _lastShape = shape;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted || !_scroll.hasClients) return;
      final end = _scroll.position.maxScrollExtent;
      if (SaarthiMotion.reduced(context)) {
        _scroll.jumpTo(end);
      } else {
        _scroll.animateTo(end, duration: SaarthiMotion.base, curve: Curves.easeOutCubic);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final vs = widget.voice.state;
    _followNewest(vs, _transcript.update(vs));
    final lang = widget.lang;
    final asking = vs.choosingYesNo && vs.choices.length == 2;
    final current = _transcript.current;
    final reply = current?.reply ?? '';
    final showAnswer = !asking && !vs.isOffline && reply.isNotEmpty;
    final thinking = !asking && reply.isEmpty && visibleVoiceStage(vs) == VoiceSessionStage.understanding;
    final listening = vs.isMicOpen || vs.transcribing;
    final caption = vs.userCaption.trim();

    return SingleChildScrollView(
      key: const Key('home_conversation'),
      controller: _scroll,
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.sm, SaarthiSpace.lg, SaarthiSpace.xl),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        spacing: SaarthiSpace.md,
        children: [
          for (final turn in _transcript.earlier) ..._earlierTurn(turn),
          _UserBubble(
            lang: lang,
            listening: listening,
            caption: vs.userCaption,
            partial: widget.partial,
            onEdit: !listening && caption.isNotEmpty && widget.onEditRequest != null
                ? () => widget.onEditRequest!(caption)
                : null,
          ),
          if (showAnswer || thinking)
            _SaarthiCard(
              lang: lang,
              children: [
                if (thinking)
                  Text(
                    voiceStageLabel(VoiceSessionStage.understanding, lang),
                    style: TextStyle(
                      fontSize: SaarthiType.body,
                      fontStyle: FontStyle.italic,
                      color: SaarthiPalette.of(context).inkMuted,
                    ),
                  )
                else
                  VoiceSessionPrompt(text: reply, style: _answerStyle(context)),
                if (showAnswer && _startsAction(vs))
                  _ModePanel(
                    mode: AssistMode.action,
                    lang: lang,
                    steps: actionPlanSteps(vs.userCaption, lang, started: vs.stage == VoiceSessionStage.launching),
                    checklistKey: const Key('voice_action_plan'),
                  )
                else if (showAnswer && _startsGuide(vs))
                  _ModePanel(
                    mode: AssistMode.guide,
                    lang: lang,
                    steps: guidePlanSteps(lang, started: vs.stage == VoiceSessionStage.launching),
                    checklistKey: const Key('voice_guide_plan'),
                  ),
                if (showAnswer && vs.choices.isNotEmpty)
                  VoiceSessionChoices(choices: vs.choices, onPick: widget.voice.tapChoice),
              ],
            ),
          if (asking)
            VoiceConfirmCard(
              question: VoiceSessionPrompt(text: vs.promptText, textAlign: TextAlign.center),
              choices: vs.choices,
              onPick: widget.voice.tapChoice,
            ),
          if (vs.isOffline) VoiceSessionOfflinePanel(lang: lang, onSelect: widget.onOfflineGuide),
          if (vs.permissionMissing) VoiceSessionPermissionButton(lang: lang, onTap: widget.onFixPermission),
        ],
      ),
    );
  }

  List<Widget> _earlierTurn(ConversationTurn turn) => [
        if (turn.said.isNotEmpty) _EarlierWords(text: turn.said),
        if (turn.reply.isNotEmpty)
          _SaarthiCard(
            lang: widget.lang,
            compact: true,
            children: [Text(turn.reply, style: _answerStyle(context, size: 17))],
          ),
      ];

  static TextStyle _answerStyle(BuildContext context, {double size = 21}) =>
      TextStyle(fontSize: size, height: 1.4, fontWeight: FontWeight.w500, color: SaarthiPalette.of(context).ink);

  /// "Do it for me" is starting: show what will happen before the other app opens.
  static bool _startsAction(VoiceSessionState vs) =>
      ActionMode.active && (vs.launchAfterSpeech || vs.stage == VoiceSessionStage.launching);

  /// A guide is about to start over the other app.
  static bool _startsGuide(VoiceSessionState vs) =>
      !ActionMode.active && (vs.launchAfterSpeech || vs.stage == VoiceSessionStage.launching);
}

/// What the user said: a frosted pill with the sound mark, the words in italics, and "You · now".
/// Once the words are final a pencil lets the user correct them.
class _UserBubble extends StatelessWidget {
  const _UserBubble({
    required this.lang,
    required this.listening,
    required this.caption,
    required this.partial,
    this.onEdit,
  });

  final AppLanguage lang;
  final bool listening;
  final String caption;
  final ValueListenable<String> partial;
  final VoidCallback? onEdit;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final edit = onEdit;
    return GlassPanel(
      radius: 30,
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.md, SaarthiSpace.md, SaarthiSpace.sm, SaarthiSpace.md),
      child: Row(
        children: [
          // Still: the microphone below already shows that Saarthi is listening.
          const SaarthiIconDisc(size: 48, child: WaveformIcon()),
          const SizedBox(width: SaarthiSpace.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                VoiceSessionCaption(
                  listening: listening,
                  lang: lang,
                  finalCaption: caption,
                  partial: partial,
                  style: TextStyle(
                    fontSize: 20,
                    height: 1.35,
                    fontStyle: FontStyle.italic,
                    color: caption.trim().isEmpty && !listening ? p.inkMuted : p.ink,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  pickLang(lang,
                      en: 'You · now',
                      ta: 'நீங்கள் · இப்போது',
                      hi: 'आप · अभी',
                      kn: 'ನೀವು · ಈಗ',
                      te: 'మీరు · ఇప్పుడు',
                      ml: 'നിങ്ങൾ · ഇപ്പോൾ'), // ta–ml: NEEDS NATIVE REVIEW
                  style: TextStyle(fontSize: 14, color: p.inkMuted),
                ),
              ],
            ),
          ),
          if (edit != null)
            IconButton(
              key: const Key('voice_edit_caption'),
              tooltip: pickLang(lang,
                  en: 'Change what I heard',
                  ta: 'நான் கேட்டதை மாற்று',
                  hi: 'जो सुना, उसे बदलें',
                  kn: 'ಕೇಳಿದ್ದನ್ನು ಬದಲಿಸಿ',
                  te: 'విన్నదాన్ని మార్చండి',
                  ml: 'കേട്ടത് മാറ്റുക'), // ta–ml: NEEDS NATIVE REVIEW
              onPressed: edit,
              icon: Icon(Icons.edit_outlined, color: p.inkMuted, size: 22),
              style: IconButton.styleFrom(minimumSize: const Size.square(SaarthiSize.minTarget)),
            ),
        ],
      ),
    );
  }
}

/// An earlier request, smaller and to the right.
class _EarlierWords extends StatelessWidget {
  const _EarlierWords({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Align(
      alignment: Alignment.centerRight,
      child: Padding(
        padding: const EdgeInsets.only(left: SaarthiSpace.xxxl),
        child: GlassPanel(
          radius: 22,
          lift: 0.5,
          padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.lg, vertical: SaarthiSpace.md),
          child: Text(text, style: TextStyle(fontSize: 17, height: 1.35, fontStyle: FontStyle.italic, color: p.ink)),
        ),
      ),
    );
  }
}

/// Saarthi's answer: a frosted card headed by the flower and the name.
class _SaarthiCard extends StatelessWidget {
  const _SaarthiCard({required this.lang, required this.children, this.compact = false});

  final AppLanguage lang;
  final List<Widget> children;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return GlassPanel(
      radius: compact ? 22 : 28,
      lift: compact ? 0.5 : 1,
      padding: EdgeInsets.all(compact ? SaarthiSpace.md + 2 : 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        spacing: compact ? SaarthiSpace.sm : SaarthiSpace.lg,
        children: [
          Row(
            children: [
              SaarthiFlower(size: compact ? 22 : 30),
              const SizedBox(width: SaarthiSpace.sm),
              Text(
                saarthiName(lang),
                style: TextStyle(fontSize: compact ? 16 : 19, fontWeight: SaarthiType.bold, color: p.ink),
              ),
            ],
          ),
          ...children,
        ],
      ),
    );
  }
}

/// What Saarthi is about to do, on a muted peach panel: the mode, one line about how it works, and
/// the steps.
class _ModePanel extends StatelessWidget {
  const _ModePanel({required this.mode, required this.lang, required this.steps, required this.checklistKey});

  final AssistMode mode;
  final AppLanguage lang;
  final List<ChecklistStep> steps;
  final Key checklistKey;

  String _line() => mode == AssistMode.action
      ? pickLang(lang,
          en: 'I’ll do each step for you, and ask before I send or save anything.',
          ta: 'ஒவ்வொரு படியையும் நான் செய்கிறேன்; அனுப்பும் அல்லது சேமிக்கும் முன் கேட்கிறேன்.',
          hi: 'हर कदम मैं करूँगी, और कुछ भेजने या सेव करने से पहले पूछूँगी।',
          kn: 'ಪ್ರತಿ ಹಂತವನ್ನು ನಾನು ಮಾಡುತ್ತೇನೆ; ಕಳುಹಿಸುವ ಅಥವಾ ಉಳಿಸುವ ಮೊದಲು ಕೇಳುತ್ತೇನೆ.',
          te: 'ప్రతి దశను నేను చేస్తాను; పంపే లేదా సేవ్ చేసే ముందు అడుగుతాను.',
          ml: 'ഓരോ ഘട്ടവും ഞാൻ ചെയ്യാം; അയക്കും മുമ്പോ സേവ് ചെയ്യും മുമ്പോ ചോദിക്കും.') // ta–ml: NEEDS NATIVE REVIEW
      : pickLang(lang,
          en: 'I’ll show you where to tap, one step at a time.',
          ta: 'எங்கே தட்ட வேண்டும் என்று ஒவ்வொரு படியாகக் காட்டுகிறேன்.',
          hi: 'कहाँ दबाना है, मैं एक-एक कदम दिखाऊँगी।',
          kn: 'ಎಲ್ಲಿ ಒತ್ತಬೇಕು ಎಂದು ಒಂದೊಂದೇ ಹಂತ ತೋರಿಸುತ್ತೇನೆ.',
          te: 'ఎక్కడ నొక్కాలో ఒక్కో దశగా చూపిస్తాను.',
          ml: 'എവിടെ ടാപ്പ് ചെയ്യണമെന്ന് ഓരോ ഘട്ടമായി കാണിക്കാം.'); // ta–ml: NEEDS NATIVE REVIEW

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    return Container(
      key: Key('voice_${mode.name}_panel'),
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.lg, SaarthiSpace.lg, SaarthiSpace.lg),
      decoration: BoxDecoration(
        gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: glass.peach),
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: glass.rim),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Icon(assistModeIcon(mode), color: p.primary, size: 28),
              const SizedBox(width: SaarthiSpace.sm),
              Expanded(
                child: Text(
                  assistModeTitle(mode, lang),
                  style: TextStyle(fontSize: 20, fontWeight: SaarthiType.bold, color: p.ink),
                ),
              ),
            ],
          ),
          const SizedBox(height: SaarthiSpace.xs),
          Text(_line(), style: TextStyle(fontSize: 16, height: 1.35, color: p.inkMuted)),
          const SizedBox(height: SaarthiSpace.md),
          StepChecklist(key: checklistKey, steps: steps),
        ],
      ),
    );
  }
}
