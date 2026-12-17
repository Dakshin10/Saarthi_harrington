import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_ui.dart';
import 'confirm_policy.dart';

enum ConfirmResult { yes, change }

/// Inline confirmation card shown inside the conversation when Saarthi needs explicit
/// confirmation before starting guidance ("Shall I guide you? [Yes] [No]").
class ConfirmCard extends StatefulWidget {
  const ConfirmCard({
    super.key,
    required this.lang,
    required this.taskText,
    required this.onYes,
    required this.onNo,
    this.listenForAnswer,
  });

  final AppLanguage lang;
  final String taskText;
  final VoidCallback onYes;
  final VoidCallback onNo;
  final Future<String?> Function()? listenForAnswer;

  @override
  State<ConfirmCard> createState() => _ConfirmCardState();
}

class _ConfirmCardState extends State<ConfirmCard> {
  bool _done = false;

  @override
  void initState() {
    super.initState();
    if (widget.listenForAnswer != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _listen());
    }
  }

  Future<void> _listen() async {
    final said = await widget.listenForAnswer!();
    if (!mounted || _done) return;
    switch (parseYesNo(said)) {
      case YesNo.yes:
        _finish(true);
      case YesNo.no:
        _finish(false);
      case YesNo.unclear:
        break; // leave buttons visible
    }
  }

  void _finish(bool yes) {
    if (_done) return;
    _done = true;
    if (yes) {
      widget.onYes();
    } else {
      widget.onNo();
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final lang = widget.lang;
    return Container(
      key: const Key('inline_confirm_card'),
      margin: const EdgeInsets.only(bottom: SaarthiSpace.md),
      padding: const EdgeInsets.all(SaarthiSpace.lg),
      decoration: BoxDecoration(
        color: p.surface,
        borderRadius: BorderRadius.circular(SaarthiRadius.card),
        border: Border.all(color: p.primary, width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            pickLang(
              lang,
              en: 'I understood this:',
              ta: 'நான் புரிந்துகொண்டது:',
              hi: 'मैंने यह समझा:',
              kn: 'ನನಗೆ ಅರ್ಥವಾಗಿದ್ದು ಇದು:',
              te: 'నాకు అర్థమైంది ఇది:',
              ml: 'എനിക്ക് മനസ്സിലായത് ഇതാണ്:',
            ),
            style: TextStyle(fontSize: SaarthiType.title, fontWeight: SaarthiType.bold, color: p.ink),
          ),
          const SizedBox(height: SaarthiSpace.sm),
          Container(
            padding: const EdgeInsets.all(SaarthiSpace.md),
            decoration: BoxDecoration(
              color: p.card,
              borderRadius: BorderRadius.circular(SaarthiRadius.control),
            ),
            child: Row(
              children: [
                ExcludeSemantics(child: Icon(Icons.touch_app_rounded, color: p.primary, size: 28)),
                const SizedBox(width: SaarthiSpace.sm),
                Expanded(
                  child: Text(
                    widget.taskText,
                    key: const Key('confirm_task_text'),
                    style: TextStyle(fontSize: SaarthiType.title, fontWeight: SaarthiType.bold, color: p.ink),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: SaarthiSpace.md),
          Text(
            pickLang(
              lang,
              en: 'Shall I guide you?',
              ta: 'நான் வழிகாட்டவா?',
              hi: 'क्या मैं आपको राह दिखाऊँ?',
              kn: 'ನಾನು ನಿಮಗೆ ದಾರಿ ತೋರಿಸಲೇ?',
              te: 'నేను మీకు దారి చూపించనా?',
              ml: 'ഞാൻ വഴി കാണിക്കട്ടെ?',
            ),
            style: TextStyle(fontSize: SaarthiType.body, fontWeight: SaarthiType.bold, color: p.ink),
          ),
          if (widget.listenForAnswer != null) ...[
            const SizedBox(height: SaarthiSpace.xs),
            Text(
              pickLang(
                lang,
                en: 'Say "yes" or "no".',
                ta: '"சரி" அல்லது "இல்லை" என்று சொல்லுங்கள்.',
                hi: '"हाँ" या "नहीं" बोलिए।',
                kn: '"ಹೌದು" ಅಥವಾ "ಇಲ್ಲ" ಎಂದು ಹೇಳಿ.',
                te: '"అవును" లేదా "కాదు" అని చెప్పండి.',
                ml: '"അതെ" അല്ലെങ്കിൽ "ഇല്ല" എന്ന് പറയൂ.',
              ),
              style: TextStyle(fontSize: SaarthiType.label, color: p.inkMuted),
            ),
          ],
          const SizedBox(height: SaarthiSpace.md),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  key: const Key('confirm_no'),
                  onPressed: () => _finish(false),
                  style: OutlinedButton.styleFrom(
                    minimumSize: const Size.fromHeight(SaarthiSize.primaryButton),
                    foregroundColor: p.ink,
                    side: BorderSide(color: p.outline),
                  ),
                  child: Text(
                    pickLang(
                      lang,
                      en: 'No',
                      ta: 'இல்லை',
                      hi: 'नहीं',
                      kn: 'ಇಲ್ಲ',
                      te: 'కాదు',
                      ml: 'ഇല്ല',
                    ),
                    style: const TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold),
                  ),
                ),
              ),
              const SizedBox(width: SaarthiSpace.md),
              Expanded(
                flex: 2,
                child: FilledButton(
                  key: const Key('confirm_yes'),
                  onPressed: () => _finish(true),
                  style: FilledButton.styleFrom(
                    minimumSize: const Size.fromHeight(SaarthiSize.primaryButton),
                    textStyle: kBigButtonText,
                  ),
                  child: Text(
                    pickLang(
                      lang,
                      en: 'Yes',
                      ta: 'ஆம்',
                      hi: 'हाँ',
                      kn: 'ಹೌದು',
                      te: 'అవును',
                      ml: 'അതെ',
                    ),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
