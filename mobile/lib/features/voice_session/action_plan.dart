import '../../core/app_language.dart';
import '../../core/step_checklist.dart';

/// The steps Saarthi is about to do in Action Mode, shown just before it leaves this screen.
/// The phone works out the exact taps later, so these lines stay general and end with the promise
/// that matters: nothing is sent or saved without asking.
List<ChecklistStep> actionPlanSteps(String goal, AppLanguage lang, {required bool started}) {
  final labels = _isWhatsAppMessage(goal) ? _messageSteps(lang) : _generalSteps(lang);
  return [
    for (var i = 0; i < labels.length; i++)
      (label: labels[i], mark: started && i == 0 ? StepMark.current : StepMark.pending),
  ];
}

/// What happens in Guide Mode once the guide starts: Saarthi points, the user taps. The guide itself
/// runs over the other app, so these lines describe the way it works, not the exact taps.
List<ChecklistStep> guidePlanSteps(AppLanguage lang, {required bool started}) {
  final labels = _guideSteps(lang);
  return [
    for (var i = 0; i < labels.length; i++)
      (label: labels[i], mark: started && i == 0 ? StepMark.current : StepMark.pending),
  ];
}

// ta / hi / kn / te / ml below: NEEDS NATIVE REVIEW.
List<String> _guideSteps(AppLanguage lang) => [
      pickLang(lang,
          en: 'Opening the right screen',
          ta: 'சரியான திரையைத் திறப்பது',
          hi: 'सही स्क्रीन खोलना',
          kn: 'ಸರಿಯಾದ ಪರದೆ ತೆರೆಯುವುದು',
          te: 'సరైన స్క్రీన్ తెరవడం',
          ml: 'ശരിയായ സ്ക്രീൻ തുറക്കൽ'),
      pickLang(lang,
          en: 'Showing you where to tap',
          ta: 'எங்கே தட்ட வேண்டும் என்று காட்டுவது',
          hi: 'कहाँ दबाना है, दिखाना',
          kn: 'ಎಲ್ಲಿ ಒತ್ತಬೇಕು ಎಂದು ತೋರಿಸುವುದು',
          te: 'ఎక్కడ నొక్కాలో చూపించడం',
          ml: 'എവിടെ ടാപ്പ് ചെയ്യണമെന്ന് കാണിക്കൽ'),
      pickLang(lang,
          en: 'Waiting for you at every step',
          ta: 'ஒவ்வொரு படியிலும் உங்களுக்காகக் காத்திருப்பது',
          hi: 'हर कदम पर आपका इंतज़ार करना',
          kn: 'ಪ್ರತಿ ಹಂತದಲ್ಲೂ ನಿಮಗಾಗಿ ಕಾಯುವುದು',
          te: 'ప్రతి దశలో మీ కోసం ఎదురుచూడడం',
          ml: 'ഓരോ ഘട്ടത്തിലും നിങ്ങൾക്കായി കാത്തിരിക്കൽ'),
    ];

const _whatsAppWords = [
  'whatsapp', 'வாட்ஸ்அப்', 'வாட்ஸப்', 'व्हाट्सएप', 'वॉट्सऐप', 'व्हाट्सऐप', //
  'ವಾಟ್ಸಾಪ್', 'వాట్సాప్', 'വാട്സാപ്പ്',
];
const _sendWords = [
  'send', 'message', 'msg', 'tell', 'அனுப்', 'செய்தி', 'भेज', 'मैसेज', 'संदेश', //
  'ಕಳುಹಿಸ', 'ಸಂದೇಶ', 'పంప', 'సందేశ', 'അയ', 'സന്ദേശ',
];

bool _isWhatsAppMessage(String goal) {
  final g = goal.toLowerCase();
  return _whatsAppWords.any(g.contains) && _sendWords.any(g.contains);
}

// kn / te / ml below: NEEDS NATIVE REVIEW.
List<String> _messageSteps(AppLanguage lang) => [
      pickLang(lang,
          en: 'Opening WhatsApp',
          ta: 'WhatsApp திறப்பது',
          hi: 'WhatsApp खोलना',
          kn: 'WhatsApp ತೆರೆಯುವುದು',
          te: 'WhatsApp తెరవడం',
          ml: 'WhatsApp തുറക്കൽ'),
      pickLang(lang,
          en: 'Selecting the chat',
          ta: 'உரையாடலைத் தேர்ந்தெடுப்பது',
          hi: 'चैट चुनना',
          kn: 'ಚಾಟ್ ಆಯ್ಕೆ ಮಾಡುವುದು',
          te: 'చాట్ ఎంచుకోవడం',
          ml: 'ചാറ്റ് തിരഞ്ഞെടുക്കൽ'),
      pickLang(lang,
          en: 'Typing the message',
          ta: 'செய்தியைத் தட்டச்சு செய்வது',
          hi: 'संदेश लिखना',
          kn: 'ಸಂದೇಶ ಟೈಪ್ ಮಾಡುವುದು',
          te: 'సందేశం టైప్ చేయడం',
          ml: 'സന്ദേശം ടൈപ്പ് ചെയ്യൽ'),
      pickLang(lang,
          en: 'Asking you before sending',
          ta: 'அனுப்பும் முன் உங்களிடம் கேட்பது',
          hi: 'भेजने से पहले आपसे पूछना',
          kn: 'ಕಳುಹಿಸುವ ಮೊದಲು ನಿಮ್ಮನ್ನು ಕೇಳುವುದು',
          te: 'పంపే ముందు మిమ్మల్ని అడగడం',
          ml: 'അയക്കും മുമ്പ് നിങ്ങളോട് ചോദിക്കൽ'),
    ];

List<String> _generalSteps(AppLanguage lang) => [
      pickLang(lang,
          en: 'Opening the app',
          ta: 'ஆப்பைத் திறப்பது',
          hi: 'ऐप खोलना',
          kn: 'ಆಪ್ ತೆರೆಯುವುದು',
          te: 'యాప్ తెరవడం',
          ml: 'ആപ്പ് തുറക്കൽ'),
      pickLang(lang,
          en: 'Doing each step for you',
          ta: 'ஒவ்வொரு படியையும் உங்களுக்காகச் செய்வது',
          hi: 'हर कदम आपके लिए करना',
          kn: 'ಪ್ರತಿ ಹಂತವನ್ನು ನಿಮಗಾಗಿ ಮಾಡುವುದು',
          te: 'ప్రతి దశను మీ కోసం చేయడం',
          ml: 'ഓരോ ഘട്ടവും നിങ്ങൾക്കായി ചെയ്യൽ'),
      pickLang(lang,
          en: 'Asking you before I send or save anything',
          ta: 'எதையும் அனுப்பும் அல்லது சேமிக்கும் முன் கேட்பது',
          hi: 'कुछ भी भेजने या सेव करने से पहले पूछना',
          kn: 'ಏನನ್ನಾದರೂ ಕಳುಹಿಸುವ ಅಥವಾ ಉಳಿಸುವ ಮೊದಲು ಕೇಳುವುದು',
          te: 'ఏదైనా పంపే లేదా సేవ్ చేసే ముందు అడగడం',
          ml: 'എന്തെങ്കിലും അയക്കും മുമ്പോ സേവ് ചെയ്യും മുമ്പോ ചോദിക്കൽ'),
    ];
