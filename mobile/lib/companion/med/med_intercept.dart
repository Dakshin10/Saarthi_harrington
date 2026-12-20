import 'med_bridge.dart';

/// Result of offering one utterance to the medicine intercept.
class MedOutcome {
  const MedOutcome({required this.handled, this.replies = const [], this.expectsAnswer = false});

  /// True when the phone answered; the text must not go to the backend.
  final bool handled;

  /// Lines shown in the chat (already spoken).
  final List<String> replies;

  /// The last reply asked a question; the next answer goes straight back to the phone.
  final bool expectsAnswer;

  static const notHandled = MedOutcome(handled: false);
}

/// Medicine questions and red flags, answered on the phone before anything reaches the backend.
///
/// Red flag: the spoken question, then a choice of 108 / call family / no. Only a tap on a call
/// button opens the dialer (pre-filled, never a call). Label answers and the medical decline are
/// vetted template lines from the phone. Everything else is not handled.
class MedIntercept {
  MedIntercept({
    required this.route,
    required this.chooseRedFlag,
    required this.redFlagAction,
    required this.confirmCallFamily,
    required this.dialFamily,
    required this.say,
  });

  final Future<MedRouteResult> Function(String text, String lang) route;

  /// Shows the help choice; returns 'ambulance', 'family' or 'no'.
  final Future<String> Function(MedRouteResult result) chooseRedFlag;
  final Future<String?> Function(String action, String lang) redFlagAction;

  /// Yes/no after a decline that offered to call the family.
  final Future<bool> Function(MedRouteResult result) confirmCallFamily;
  final Future<bool> Function() dialFamily;
  final Future<void> Function(String line) say;

  /// Cheap on-phone pre-check: could [text] be a red flag or a medicine question? A deliberate
  /// superset of the native rules (redflag_rules.json and MedQuestionRouter), so only text that
  /// cannot match skips the native check. Tested against every positive red-flag phrase.
  static bool mightHandle(String text) {
    final t = _fold(text.toLowerCase());
    return _purposeEn.hasMatch(t) || _stems.any((s) => t.contains(_fold(s)));
  }

  /// Hindi spelling variants: nukta dropped (also from precomposed letters), chandrabindu as anusvara.
  static String _fold(String s) {
    final out = StringBuffer();
    for (final r in s.runes) {
      if (r == 0x093C) continue;
      if (r == 0x0901) {
        out.writeCharCode(0x0902);
      } else if (r >= 0x0958 && r <= 0x095F) {
        out.writeCharCode(const [0x0915, 0x0916, 0x0917, 0x091C, 0x0921, 0x0922, 0x092B, 0x092F][r - 0x0958]);
      } else {
        out.writeCharCode(r);
      }
    }
    return out.toString();
  }

  /// "What is <saved label> for?": the label itself is not known here.
  static final RegExp _purposeEn = RegExp(r"\bwhat(\s+is|\s+are|'s)\s+.+\s+for\b|\bwhy do i take\b|\buse of\b");

  /// Tamil, Hindi, Kannada, Telugu, Malayalam and romanised stems: NEEDS NATIVE REVIEW.
  static const List<String> _stems = [
    // English and romanised Tamil / Hindi.
    'chest', 'heart', 'cardiac', 'breath', 'gasp', 'chok', 'stroke', 'droop', 'twist', 'slur', 'numb', 'paraly',
    'faint', 'passed out', 'unconscious', 'not waking', 'wake up', 'not responding', 'collaps', 'get up', 'bleed', 'blood',
    'seizure', 'convuls', 'fits', 'fit ', 'poison', 'overdose', 'too many', 'swallow', 'swell', 'throat', 'tongue', 'lips',
    'die', 'kill myself', 'suicide', 'end my life', 'ambulance', 'emergency', 'move my', 'speak properly', 'talk properly',
    'medicine', 'medication', 'tablet', 'pill', 'dose', 'dosage', 'capsule', 'syrup', 'injection', 'insulin', 'side effect',
    'bp', 'pressure', 'sugar', 'diabet', 'cholesterol', 'thyroid', 'fever', 'cough', 'pain', 'headache', 'vomit',
    'paracetamol', 'dolo', 'crocin', 'metformin', 'antibiotic', 'doctor',
    'nenj', 'maarbu', 'vali', 'moochu', 'mayak', 'mayang', 'ratham', 'ratha', 'valippu', 'visham', 'thondai', 'saaga', 'saagan',
    'tharkolai', 'pakkav', 'konal', 'oru pakkam', 'maathirai', 'mathirai', 'marundh', 'marunth', 'kaichal', 'irumal', 'sakkarai',
    'oosi', 'ethuk', 'edhuk', 'yethuk', 'seene', 'seena', 'sine me', 'chhati', 'chati', 'dard', 'saans', 'sans ', 'dam ghut',
    'lakwa', 'lakva', 'tedha', 'sunn', 'behosh', 'hosh', 'gir gay', 'uth nahi', 'khoon', 'ulti', 'daura', 'mirgi', 'zeher',
    'zehar', 'jahar', 'goli', 'gala ', 'marna', 'khudkushi', 'aatmahatya', 'bulao', 'chahiye', 'dawa', 'dawai', 'davai',
    'bukhar', 'khansi', 'kaun si', 'kaunsi', 'kis liye', 'kisliye', 'kis kaam', 'koopidu', 'venum',
    // "I took it" (native rules mark a dose only while one is open).
    'took', 'taken', 'did take', 'did i take', 'li kya', 'liya kya', 'saapt', 'saapit', 'sapten', 'potten', 'pottut', 'pottuten', 'eduthen', 'eduthut', 'le li', 'kha li',
    // Tamil.
    'நெஞ்ச', 'மார்பு', 'மாரடைப்பு', 'ஹார்ட்', 'மூச்சு', 'பக்கவாத', 'கோணல', 'மரத்து', 'உணர்ச்சி', 'பேச்சு', 'மயக்க',
    'மயங்கி', 'சுயநினைவு', 'எழுந்திருக்க', 'எழ முடிய', 'ரத்த', 'இரத்த', 'வலிப்பு', 'விஷ', 'மாத்திரை', 'மருந்து', 'தொண்டை',
    'நாக்கு', 'சாக', 'தற்கொலை', 'ஆம்புலன்ஸ்', 'ஊசி', 'காய்ச்சல்', 'இருமல்', 'வலி', 'சர்க்கரை', 'சுகர்', 'பிபி', 'டோஸ்',
    'டாக்டர்', 'எதுக்கு', 'எதற்கு', 'கை கால்', 'சாப்பிட்ட', 'சாப்ட', 'போட்டு', 'போட்டேன', 'எடுத்த',
    // Hindi.
    'सीन', 'सीना', 'छाती', 'दर्द', 'दबाव', 'भारी', 'जकड़', 'दिल', 'हार्ट', 'अटैक', 'सांस', 'साँस', 'दम घुट', 'लकवा', 'मुंह',
    'मुँह', 'सुन्न', 'बोल नहीं', 'हाथ नहीं', 'बेहोश', 'होश', 'गिर', 'उठ नहीं', 'खून', 'उल्टी', 'दौरा', 'मिर्गी', 'जहर', 'ज़हर',
    'गोली', 'गोलियां', 'गोलियाँ', 'गला', 'गले', 'जीभ', 'मरना', 'आत्महत्या', 'खुद को मार', 'एंबुलेंस', 'एम्बुलेंस', 'दवा',
    'दवाई', 'खुराक', 'डोज', 'इंजेक्शन', 'बुखार', 'खांसी', 'खाँसी', 'शुगर', 'बीपी', 'डॉक्टर', 'कौन सी', 'कौनसी', 'किस लिए',
    'किसलिए', 'किस काम', 'ले ली', 'ले लिया', 'खा ली', 'खा लिया',
    // Kannada, Telugu, Malayalam (romanised): NEEDS NATIVE REVIEW.
    'ede ', 'usir', 'jwara', 'kemmu', 'novu', 'maatre', 'aushadh', 'yaake',
    'chaati', 'gunde', 'oopiri', 'noppi', 'jvaram', 'daggu', 'mandu', 'maatra', 'enduku',
    'shwas', 'chuma', 'vedana', 'gulika', 'marunn', 'enthin',
    // Kannada: NEEDS NATIVE REVIEW.
    'ಎದೆ', 'ಹೃದಯ', 'ಹಾರ್ಟ್', 'ಉಸಿರು', 'ಪಾರ್ಶ್ವವಾಯು', 'ಲಕ್ವಾ', 'ಜೋಮು', 'ಮರಗಟ್ಟ', 'ಪ್ರಜ್ಞೆ', 'ಮೂರ್ಛೆ', 'ತಲೆತಿರುಗ',
    'ಏಳಲು ಆಗ', 'ಮಾತನಾಡಲು ಆಗ', 'ರಕ್ತ', 'ಫಿಟ್ಸ್', 'ವಿಷ', 'ಮಾತ್ರೆ', 'ಔಷಧ', 'ಗಂಟಲು', 'ನಾಲಿಗೆ', 'ಸಾಯ', 'ಆತ್ಮಹತ್ಯೆ',
    'ಆಂಬ್ಯುಲೆನ್ಸ್', 'ಇಂಜೆಕ್ಷನ್', 'ಜ್ವರ', 'ಕೆಮ್ಮು', 'ನೋವು', 'ಶುಗರ್', 'ಸಕ್ಕರೆ', 'ಬಿಪಿ', 'ಡೋಸ್', 'ಡಾಕ್ಟರ್', 'ವೈದ್ಯ',
    'ವಾಂತಿ', 'ಯಾಕೆ', 'ಯಾವುದಕ್ಕೆ', 'ತೆಗೆದುಕೊಂಡೆ', 'ತಗೊಂಡೆ',
    // Telugu: NEEDS NATIVE REVIEW.
    'ఛాతీ', 'గుండె', 'హార్ట్', 'ఊపిరి', 'శ్వాస', 'పక్షవాత', 'తిమ్మిరి', 'స్పృహ', 'మూర్ఛ', 'కళ్ళు తిరుగ', 'లేవలేక',
    'మాట్లాడలేక', 'రక్త', 'ఫిట్స్', 'విషం', 'మాత్ర', 'మందు', 'గొంతు', 'నాలుక', 'చనిపో', 'చచ్చి', 'ఆత్మహత్య',
    'అంబులెన్స్', 'ఇంజెక్షన్', 'జ్వరం', 'దగ్గు', 'నొప్పి', 'షుగర్', 'బీపీ', 'డోస్', 'డాక్టర్', 'వాంతి', 'ఎందుకు',
    'దేనికి', 'వేసుకున్నా', 'తీసుకున్నా',
    // Malayalam: NEEDS NATIVE REVIEW.
    'നെഞ്ച', 'ഹൃദയ', 'ഹാർട്ട്', 'ശ്വാസ', 'തളർവാത', 'സ്ട്രോക്ക്', 'മരവിപ്പ്', 'ബോധ', 'തലകറങ്ങ', 'എഴുന്നേൽക്കാൻ',
    'സംസാരിക്കാൻ', 'രക്ത', 'അപസ്മാര', 'ഫിറ്റ്സ്', 'വിഷ', 'ഗുളിക', 'മരുന്ന', 'തൊണ്ട', 'നാക്ക്', 'മരിക്ക', 'ചാക',
    'ആത്മഹത്യ', 'ആംബുലൻസ്', 'ഇഞ്ചക്ഷൻ', 'കുത്തിവ', 'പനി', 'ചുമ', 'വേദന', 'ഷുഗർ', 'പഞ്ചസാര', 'ബിപി', 'ഡോസ്',
    'ഡോക്ടർ', 'ഛർദ്ദി', 'എന്തിന', 'കഴിച്ചു',
  ];

  Future<MedOutcome> handle(String text, String lang) async {
    final r = await route(text, lang);
    final spoken = r.text;
    switch (r.kind) {
      case 'red_flag':
        final choice = await chooseRedFlag(r);
        final after = await redFlagAction(choice, lang);
        final replies = [if (spoken != null) spoken, if (after != null) after];
        if (after != null) await say(after);
        return MedOutcome(handled: true, replies: replies);
      case 'answer':
      case 'taken':
        if (spoken == null) return MedOutcome.notHandled;
        await say(spoken);
        return MedOutcome(handled: true, replies: [spoken], expectsAnswer: r.expectsAnswer);
      case 'decline':
        if (spoken == null) return MedOutcome.notHandled;
        if (r.offerFamily) {
          if (await confirmCallFamily(r)) await dialFamily();
        } else {
          await say(spoken);
        }
        return MedOutcome(handled: true, replies: [spoken]);
      default:
        return MedOutcome.notHandled;
    }
  }
}
