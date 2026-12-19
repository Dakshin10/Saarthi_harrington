import 'package:flutter/material.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../../core/app_language.dart';
import '../../core/saarthi_glass.dart';
import '../companion_bridge.dart';
import 'family_link_api.dart';

/// Shows the one-time pairing code as a QR the family scans with the phone camera, plus the
/// digits in large print for typing. Nothing private is in the QR: only the dashboard URL and
/// the 6-digit code, which expires in 24 hours and works once.
class FamilyPairView extends StatelessWidget {
  const FamilyPairView({super.key, required this.pairing});

  final FamilyPairing pairing;

  static String spacedCode(String code) =>
      code.length == 6 ? '${code.substring(0, 3)} ${code.substring(3)}' : code;

  @override
  Widget build(BuildContext context) {
    final lang = appLanguage.value;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            pickLang(
              lang,
              en: 'Ask your family to scan this with their phone camera.',
              ta: 'உங்கள் குடும்பத்தினர் தங்கள் ஃபோன் கேமராவால் இதை ஸ்கேன் செய்யச் சொல்லுங்கள்.',
              hi: 'अपने परिवार से कहें कि वे अपने फ़ोन कैमरे से इसे स्कैन करें।',
              kn: 'ನಿಮ್ಮ ಕುಟುಂಬದವರಿಗೆ ಅವರ ಫೋನ್ ಕ್ಯಾಮೆರಾದಿಂದ ಇದನ್ನು ಸ್ಕ್ಯಾನ್ ಮಾಡಲು ಹೇಳಿ.',
              te: 'మీ కుటుంబ సభ్యులను వారి ఫోన్ కెమెరాతో దీన్ని స్కాన్ చేయమని చెప్పండి.',
              ml: 'നിങ്ങളുടെ കുടുംബാംഗങ്ങളോട് അവരുടെ ഫോൺ ക്യാമറ കൊണ്ട് ഇത് സ്കാൻ ചെയ്യാൻ പറയൂ.',
            ),
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: 16),
          Container(
            // Plain white behind the code: phone cameras need the contrast.
            decoration: SaarthiGlass.of(context).paneBox(colors: const [Colors.white, Colors.white]),
            padding: const EdgeInsets.all(20),
            child: QrImageView(
              key: const Key('family_pair_qr'),
              data: pairing.url,
              size: 240,
              backgroundColor: Colors.white,
              semanticsLabel: pickLang(lang, en: 'Pairing QR code', ta: 'இணைப்பு QR குறியீடு', hi: 'जोड़ने का QR कोड', kn: 'ಜೋಡಿಸುವ QR ಕೋಡ್', te: 'జత చేసే QR కోడ్', ml: 'ബന്ധിപ്പിക്കാനുള്ള QR കോഡ്'),
            ),
          ),
          const SizedBox(height: 16),
          Text(
            spacedCode(pairing.code),
            key: const Key('family_pair_code'),
            style: Theme.of(context).textTheme.displaySmall?.copyWith(fontWeight: FontWeight.w800, letterSpacing: 4),
          ),
          const SizedBox(height: 8),
          Text(
            pickLang(
              lang,
              en: 'Works once. Expires in 24 hours.',
              ta: 'ஒரு முறை மட்டும். 24 மணி நேரத்தில் காலாவதியாகும்.',
              hi: 'केवल एक बार। 24 घंटे में समाप्त।',
              kn: 'ಒಂದೇ ಬಾರಿ ಬಳಸಬಹುದು. 24 ಗಂಟೆಗಳಲ್ಲಿ ಮುಗಿಯುತ್ತದೆ.',
              te: 'ఒక్కసారి మాత్రమే. 24 గంటల్లో గడువు ముగుస్తుంది.',
              ml: 'ഒരിക്കൽ മാത്രം. 24 മണിക്കൂറിൽ കാലാവധി തീരും.',
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}

/// Creates a pairing on the server (explicit family-sharing consent) and shows the QR.
class FamilyPairScreen extends StatefulWidget {
  const FamilyPairScreen({super.key, required this.api, required this.elderName, this.elderAge});

  final FamilyLinkApi api;
  final String elderName;

  /// Asked at onboarding; the family sees it next to the name. Null when not given.
  final int? elderAge;

  @override
  State<FamilyPairScreen> createState() => _FamilyPairScreenState();
}

class _FamilyPairScreenState extends State<FamilyPairScreen> {
  late final Future<FamilyPairing?> _pairing = _create();

  Future<FamilyPairing?> _create() async {
    final p = await widget.api.createPairing(elderName: widget.elderName, elderAge: widget.elderAge);
    if (p != null) {
      // Pairing is the senior's explicit choice to share with family.
      await CompanionBridge.setConsent('share_with_family', true);
      await CompanionBridge.setFamilyLink(familyId: p.familyId);
    }
    return p;
  }

  @override
  Widget build(BuildContext context) {
    final lang = appLanguage.value;
    return SaarthiScaffold(
      appBar: AppBar(title: Text(pickLang(lang, en: 'Connect family', ta: 'குடும்பத்தை இணை', hi: 'परिवार जोड़ें', kn: 'ಕುಟುಂಬವನ್ನು ಜೋಡಿಸಿ', te: 'కుటుంబాన్ని జత చేయండి', ml: 'കുടുംബത്തെ ബന്ധിപ്പിക്കുക'))),
      body: Center(
        child: SingleChildScrollView(
          child: FutureBuilder<FamilyPairing?>(
            future: _pairing,
            builder: (context, snap) {
              if (snap.connectionState != ConnectionState.done) {
                return const CircularProgressIndicator();
              }
              final p = snap.data;
              if (p == null) {
                return Padding(
                  padding: const EdgeInsets.all(24),
                  child: Text(
                    pickLang(
                      lang,
                      en: 'Could not reach Saarthi. Check the internet and try again.',
                      ta: 'சாரதியை அடைய முடியவில்லை. இணையத்தை சரிபார்த்து மீண்டும் முயற்சிக்கவும்.',
                      hi: 'सारथी से जुड़ नहीं पाए। इंटरनेट जाँचें और फिर कोशिश करें।',
                      kn: 'ಸಾರಥಿಯನ್ನು ಸಂಪರ್ಕಿಸಲು ಆಗಲಿಲ್ಲ. ಇಂಟರ್ನೆಟ್ ಪರಿಶೀಲಿಸಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
                      te: 'సారథిని చేరుకోలేకపోయాం. ఇంటర్నెట్ చూసి మళ్ళీ ప్రయత్నించండి.',
                      ml: 'സാരഥിയുമായി ബന്ധപ്പെടാനായില്ല. ഇന്റർനെറ്റ് നോക്കി വീണ്ടും ശ്രമിക്കൂ.',
                    ),
                    textAlign: TextAlign.center,
                  ),
                );
              }
              return FamilyPairView(pairing: p);
            },
          ),
        ),
      ),
    );
  }
}
