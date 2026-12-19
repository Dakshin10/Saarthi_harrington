import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';
import '../../core/step_checklist.dart';
import '../voice_session/action_plan.dart';
import '../voice_session/voice_confirm_card.dart';
import '../voice_session/voice_session_driver.dart';
import '../voice_session/voice_session_types.dart';
import '../voice_session/voice_session_widgets.dart';

/// The conversation on the main screen, under the microphone: what the user said, Saarthi's answer
/// and its buttons. Guide steps are never listed here.
class HomeConversation extends StatelessWidget {
  const HomeConversation({
    super.key,
    required this.lang,
    required this.voice,
    required this.partial,
    required this.onOfflineGuide,
    required this.onFixPermission,
    required this.onClose,
  });

  final AppLanguage lang;
  final VoiceSessionDriver voice;

  /// The words heard so far, while the user is still talking.
  final ValueListenable<String> partial;
  final ValueChanged<String> onOfflineGuide;
  final VoidCallback onFixPermission;
  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) {
    final vs = voice.state;
    final asking = vs.choosingYesNo && vs.choices.length == 2;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: SaarthiSpace.md,
      children: [
        _card(context, vs, asking: asking),
        if (asking)
          VoiceConfirmCard(
            question: VoiceSessionPrompt(text: vs.promptText, textAlign: TextAlign.center),
            choices: vs.choices,
            onPick: voice.tapChoice,
          ),
        if (vs.isOffline) VoiceSessionOfflinePanel(lang: lang, onSelect: onOfflineGuide),
        if (vs.permissionMissing) VoiceSessionPermissionButton(lang: lang, onTap: onFixPermission),
      ],
    );
  }

  Widget _card(BuildContext context, VoiceSessionState vs, {required bool asking}) {
    final showAnswer = !asking && !vs.isOffline && vs.promptText.isNotEmpty;
    return Container(
      key: const Key('home_conversation'),
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.xs, SaarthiSpace.xs, SaarthiSpace.lg),
      decoration: SaarthiGlass.of(context).paneBox(),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(top: SaarthiSpace.md),
                  child: VoiceSessionCaption(
                    listening: vs.isMicOpen || vs.transcribing,
                    lang: lang,
                    finalCaption: vs.userCaption,
                    partial: partial,
                  ),
                ),
              ),
              _closeButton(context),
            ],
          ),
          if (showAnswer)
            Padding(
              padding: const EdgeInsets.only(top: SaarthiSpace.sm, right: SaarthiSpace.md),
              child: _answer(vs),
            ),
        ],
      ),
    );
  }

  Widget _answer(VoiceSessionState vs) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        spacing: SaarthiSpace.md,
        children: [
          VoiceSessionPrompt(text: vs.promptText),
          if (_startsAction(vs))
            StepChecklist(
              key: const Key('voice_action_plan'),
              steps: actionPlanSteps(vs.userCaption, lang, started: vs.stage == VoiceSessionStage.launching),
            ),
          if (vs.choices.isNotEmpty) VoiceSessionChoices(choices: vs.choices, onPick: voice.tapChoice),
        ],
      );

  /// "Do it for me" is starting: show what will happen before the other app opens.
  static bool _startsAction(VoiceSessionState vs) =>
      ActionMode.active && (vs.launchAfterSpeech || vs.stage == VoiceSessionStage.launching);

  Widget _closeButton(BuildContext context) => IconButton(
        key: const Key('voice_session_close'),
        tooltip: pickLang(
          lang,
          en: 'Stop talking',
          ta: 'பேச்சை நிறுத்து',
          hi: 'बातचीत बंद करें',
          kn: 'ಮಾತು ನಿಲ್ಲಿಸಿ', // NEEDS NATIVE REVIEW
          te: 'మాట్లాడటం ఆపండి', // NEEDS NATIVE REVIEW
          ml: 'സംസാരം നിർത്തുക', // NEEDS NATIVE REVIEW
        ),
        onPressed: onClose,
        icon: Icon(Icons.close_rounded, size: 26, color: SaarthiPalette.of(context).ink),
        style: IconButton.styleFrom(minimumSize: const Size.square(48)),
      );
}
