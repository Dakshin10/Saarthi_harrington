import 'package:flutter/material.dart';

import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';

/// A yes/no question on a raised, glowing card: "No" on the left, "Yes" on the right.
/// [choices] keeps the order used by the conversation: 0 is yes, 1 is no.
class VoiceConfirmCard extends StatelessWidget {
  const VoiceConfirmCard({super.key, required this.question, required this.choices, required this.onPick});

  final Widget question;
  final List<String> choices;
  final void Function(int index, String label) onPick;

  // The style sits on the Text: a button textStyle would drop the app's language fonts.
  static const _label = TextStyle(fontSize: 20, fontWeight: FontWeight.w700);
  static const _size = Size.fromHeight(64);
  static const _inset = EdgeInsets.symmetric(horizontal: SaarthiSpace.md, vertical: SaarthiSpace.md);

  @override
  Widget build(BuildContext context) {
    final bigText = MediaQuery.textScalerOf(context).scale(10) > 14;
    final yes = _yes();
    final no = _no(context);
    return Container(
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.xxl, SaarthiSpace.xl, SaarthiSpace.xl),
      decoration: SaarthiGlass.of(context).sheetBox(),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          question,
          const SizedBox(height: SaarthiSpace.xl),
          if (bigText) ...[
            yes,
            const SizedBox(height: SaarthiSpace.md),
            no,
          ] else
            Row(
              children: [
                Expanded(flex: 7, child: no),
                const SizedBox(width: SaarthiSpace.lg),
                Expanded(flex: 8, child: yes),
              ],
            ),
        ],
      ),
    );
  }

  Widget _yes() => FilledButton(
        key: const Key('voice_session_choice_0'),
        onPressed: () => onPick(0, choices[0]),
        style: FilledButton.styleFrom(minimumSize: _size, padding: _inset),
        child: Text(choices[0], textAlign: TextAlign.center, style: _label),
      );

  Widget _no(BuildContext context) => OutlinedButton(
        key: const Key('voice_session_choice_1'),
        onPressed: () => onPick(1, choices[1]),
        style: OutlinedButton.styleFrom(
          minimumSize: _size,
          padding: _inset,
          foregroundColor: SaarthiPalette.of(context).ink,
        ),
        child: Text(choices[1], textAlign: TextAlign.center, style: _label),
      );
}
