import 'package:flutter/material.dart';

import '../../core/app_language.dart';

/// A10 voice test: plays a sample line and asks "Can you hear me clearly?".
/// Slower lowers the saved speech speed; Louder opens the phone's own volume control, so the
/// senior sets the volume themself. Both play the sample again.
class VoiceTestCard extends StatefulWidget {
  const VoiceTestCard({
    super.key,
    required this.lang,
    required this.speak,
    required this.slower,
    required this.louder,
    this.onHeard,
  });

  final AppLanguage lang;
  final Future<void> Function(String text) speak;
  final Future<void> Function() slower;
  final Future<void> Function() louder;

  /// Called when she answers "Yes, clearly" (Maga port E19: the family sees the tick).
  final Future<void> Function()? onHeard;

  @override
  State<VoiceTestCard> createState() => _VoiceTestCardState();
}

enum _Stage { idle, asked, ok }

class _VoiceTestCardState extends State<VoiceTestCard> {
  _Stage _stage = _Stage.idle;

  String get _sample => pickLang(
        widget.lang,
        en: 'Hello. I am Saarthi. I will guide you one step at a time.',
        ta: 'வணக்கம். நான் சாரதி. ஒவ்வொரு படியாக உங்களுக்கு வழிகாட்டுவேன்.',
        hi: 'नमस्ते। मैं सारथी हूँ। मैं आपको एक-एक कदम बताऊँगी।',
        kn: 'ನಮಸ್ಕಾರ. ನಾನು ಸಾರಥಿ. ಒಂದೊಂದೇ ಹಂತವಾಗಿ ನಿಮಗೆ ದಾರಿ ತೋರಿಸುತ್ತೇನೆ.',
        te: 'నమస్కారం. నేను సారథి. ఒక్కో అడుగుగా మీకు దారి చూపిస్తాను.',
        ml: 'നമസ്കാരം. ഞാൻ സാരഥി. ഓരോ ഘട്ടമായി ഞാൻ നിങ്ങളെ സഹായിക്കാം.',
      );

  Future<void> _play() async {
    setState(() => _stage = _Stage.asked);
    await widget.speak(_sample);
  }

  Future<void> _then(Future<void> Function() change) async {
    await change();
    await widget.speak(_sample);
  }

  @override
  Widget build(BuildContext context) {
    final lang = widget.lang;
    final big = const TextStyle(fontSize: 18);
    return Card(
      key: const Key('voice_test_card'),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              pickLang(lang, en: 'Voice test', ta: 'குரல் சோதனை', hi: 'आवाज़ जाँच', kn: 'ಧ್ವನಿ ಪರೀಕ್ಷೆ', te: 'వాయిస్ పరీక్ష', ml: 'ശബ്ദ പരിശോധന'),
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 12),
            if (_stage == _Stage.idle)
              OutlinedButton.icon(
                key: const Key('voice_test_play'),
                onPressed: _play,
                icon: const Icon(Icons.volume_up_outlined),
                label: Text(pickLang(lang, en: 'Play a sample', ta: 'மாதிரி கேளுங்கள்', hi: 'नमूना सुनें', kn: 'ಮಾದರಿ ಕೇಳಿ', te: 'నమూనా వినండి', ml: 'സാമ്പിൾ കേൾക്കൂ'), style: big),
              ),
            if (_stage == _Stage.asked) ...[
              Text(
                pickLang(
                  lang,
                  en: 'Can you hear me clearly?',
                  ta: 'நான் பேசுவது தெளிவாகக் கேட்கிறதா?',
                  hi: 'क्या आपको मेरी आवाज़ साफ़ सुनाई दे रही है?',
                  kn: 'ನನ್ನ ಧ್ವನಿ ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸುತ್ತಿದೆಯೇ?',
                  te: 'నా మాట స్పష్టంగా వినిపిస్తోందా?',
                  ml: 'ഞാൻ പറയുന്നത് വ്യക്തമായി കേൾക്കാമോ?',
                ),
                style: big,
              ),
              const SizedBox(height: 12),
              FilledButton(
                key: const Key('voice_test_yes'),
                onPressed: () {
                  setState(() => _stage = _Stage.ok);
                  widget.onHeard?.call();
                },
                child: Text(pickLang(lang, en: 'Yes, clearly', ta: 'ஆம், தெளிவாக', hi: 'हाँ, साफ़', kn: 'ಹೌದು, ಸ್ಪಷ್ಟವಾಗಿ', te: 'అవును, స్పష్టంగా', ml: 'അതെ, വ്യക്തമായി'), style: big),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      key: const Key('voice_test_slower'),
                      onPressed: () => _then(widget.slower),
                      child: Text(pickLang(lang, en: 'Slower', ta: 'மெதுவாக', hi: 'धीरे', kn: 'ನಿಧಾನವಾಗಿ', te: 'నెమ్మదిగా', ml: 'പതുക്കെ'), style: big),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: OutlinedButton(
                      key: const Key('voice_test_louder'),
                      onPressed: () => _then(widget.louder),
                      child: Text(pickLang(lang, en: 'Louder', ta: 'சத்தமாக', hi: 'तेज़', kn: 'ಜೋರಾಗಿ', te: 'గట్టిగా', ml: 'ഉച്ചത്തിൽ'), style: big),
                    ),
                  ),
                ],
              ),
            ],
            if (_stage == _Stage.ok)
              Text(
                pickLang(
                  lang,
                  en: 'Good. You can change the speed later in Settings.',
                  ta: 'நல்லது. வேகத்தை பிறகு அமைப்புகளில் மாற்றலாம்.',
                  hi: 'बढ़िया। गति बाद में सेटिंग्स में बदल सकते हैं।',
                  kn: 'ಒಳ್ಳೆಯದು. ವೇಗವನ್ನು ನಂತರ ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಬದಲಿಸಬಹುದು.',
                  te: 'మంచిది. వేగాన్ని తర్వాత సెట్టింగ్స్‌లో మార్చుకోవచ్చు.',
                  ml: 'നല്ലത്. വേഗം പിന്നീട് സെറ്റിംഗ്സിൽ മാറ്റാം.',
                ),
                key: const Key('voice_test_ok'),
                style: big,
              ),
          ],
        ),
      ),
    );
  }
}
