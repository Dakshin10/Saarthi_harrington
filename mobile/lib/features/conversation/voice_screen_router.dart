/// Destinations inside Saarthi that can be opened directly by local voice/text intent.
enum VoiceScreenTarget { medicines, family, settings }

/// Matches simple local navigation intents across all 6 languages before hitting the backend.
/// Returns null for anything else (including external-app tasks like "WhatsApp settings").
VoiceScreenTarget? matchVoiceScreenTarget(String raw) {
  final text = raw.trim().toLowerCase();
  if (text.isEmpty) return null;

  if (_medicineKeywords.any(text.contains)) {
    return VoiceScreenTarget.medicines;
  }
  if (_familyKeywords.any(text.contains)) {
    return VoiceScreenTarget.family;
  }
  if (_meansOwnSettings(text)) return VoiceScreenTarget.settings;
  final speech = text.replaceAll(RegExp("(saarthi|sarthi|sarathi)['’]s "), '');
  if (!_externalAppMarkers.any(text.contains) && _speechKeywords.any(speech.contains)) {
    return VoiceScreenTarget.settings;
  }
  return null;
}

/// "Settings" nearly always means the phone's. It means Saarthi's own page only when the request is
/// nothing but the word (with "open" or "show"), or when it names Saarthi.
bool _meansOwnSettings(String text) {
  final words = text.split(_wordBreak).where((w) => w.isNotEmpty).toList();
  if (!words.any(_isSettings)) return false;
  _dropAddress(words);
  if (words.any(_isSaarthi)) return true;
  return words.every((w) => _isSettings(w) || _fillers.contains(w) || _openOrShow.any(w.startsWith));
}

/// Takes away a "Saarthi" that only calls the helper: "Saarthi, open Digital Wellbeing in Settings".
void _dropAddress(List<String> words) {
  if (words.length > 1 && _greetings.contains(words.first)) words.removeAt(0);
  if (words.length > 1 && _saarthiNames.contains(words.first) && !_ofSaarthi.contains(words[1])) words.removeAt(0);
  if (words.length > 1 && _saarthiNames.contains(words.last)) {
    if (!const {'of', 'for', 'in'}.contains(words[words.length - 2])) words.removeLast();
  }
}

bool _isSettings(String word) => _settingsWords.any(word.startsWith);
bool _isSaarthi(String word) => _saarthiNames.any(word.startsWith);

final RegExp _wordBreak = RegExp(r'[\s,.!?;:"()।\-]+');

/// The beginning of the word: Indian languages add endings to it.
const List<String> _settingsWords = [
  'setting', 'அமைப்புக', 'செட்டிங்', 'सेटिंग', 'ಸೆಟ್ಟಿಂಗ್', 'ಸೆಟಿಂಗ್', 'సెట్టింగ్', 'సెటింగ్', //
  'സെറ്റിംഗ', 'സെറ്റിങ്',
];

const List<String> _saarthiNames = [
  'saarthi', 'sarthi', 'sarathi', 'சாரதி', 'सारथी', 'सारथि', 'ಸಾರಥಿ', 'సారథి', 'സാരഥി', //
];

/// After the name, these make it the owner: "Saarthi app settings", "सारथी की सेटिंग्स".
const Set<String> _ofSaarthi = {'app', 'ஆப்', 'ऐप', 'की', 'के', 'का', 'ಆಪ್', 'ಆ್ಯಪ್', 'యాప్', 'ആപ്പ്'};

const Set<String> _greetings = {'hey', 'hi', 'hello', 'ok', 'okay'};

const Set<String> _fillers = {
  'the', 'me', 'please', 'ஐ', 'தயவுசெய்து', 'को', 'कृपया', 'मुझे', 'कर', 'करो', 'करें', 'दो', 'दीजिए', //
  'ಮಾಡಿ', 'ಮಾಡು', 'ದಯವಿಟ್ಟು', 'దయచేసి', 'ദയവായി', 'pannu', 'pannunga', 'karo', 'maadi', 'cheyyi', 'cheyyu',
};

/// "Open" and "show", by the beginning of the word.
const List<String> _openOrShow = [
  'open', 'show', 'திற', 'காட்ட', 'ஓபன்', 'பண்ண', 'खोल', 'दिखा', 'ओपन', 'ತೆರೆ', 'ತೋರಿಸ', 'ಓಪನ್', //
  'తెర', 'చూపి', 'చూపు', 'ఓపెన్', 'చేయ', 'തുറ', 'കാണി', 'ഓപ്പൺ', 'ചെയ്യ', 'kholo', 'dikhao', 'thira', 'kaattu',
];

const List<String> _medicineKeywords = [
  // English
  'add medicine',
  'add a medicine',
  'add medicines',
  'show medicine',
  'show medicines',
  'show my medicine',
  'show my medicines',
  'open medicine',
  'open medicines',
  'my medicines',
  'medicine list',
  'medicine reminder',
  'medicine reminders',
  'add pill',
  'add tablet',
  'show pills',
  'show tablets',
  // Tamil
  'மருந்து சேர்',
  'மருந்துகள் சேர்',
  'மருந்து காட்டு',
  'மருந்துகள் காட்டு',
  'என் மருந்து',
  'மருந்துகள்',
  'மருந்து நினைவூட்டல்',
  'மாத்திரை சேர்',
  'மாத்திரை காட்டு',
  // Hindi
  'दवा जोड़',
  'दवाई जोड़',
  'दवाइयाँ जोड़',
  'दवाइयां जोड़',
  'दवा दिखा',
  'दवाई दिखा',
  'दवाइयाँ दिखा',
  'दवाइयां दिखा',
  'मेरी दवा',
  'मेरी दवाई',
  'दवाइयां',
  'दवाइयाँ',
  'दवा रिमाइंडर',
  'गोली जोड़',
  'गोली दिखा',
  // Kannada
  'ಔಷಧಿ ಸೇರಿಸು',
  'ಔಷಧಿ ಸೇರಿಸಿ',
  'ಔಷಧಿ ತೋರಿಸು',
  'ಔಷಧಿ ತೋರಿಸಿ',
  'ನನ್ನ ಔಷಧಿ',
  'ಔಷಧಿಗಳು',
  'ಔಷಧಿ ಜ್ಞಾಪನೆ',
  // Telugu
  'మందు చేర్చు',
  'మందులు చేర్చు',
  'మందు చూపించు',
  'మందులు చూపించు',
  'నా మందులు',
  'మందుల రిమైండర్',
  // Malayalam
  'മരുന്ന് ചേർക്ക',
  'മരുന്ന് കാണിക്ക',
  'എന്റെ മരുന്ന്',
  'മരുന്നുകൾ',
  'മരുന്ന് ഓർമ്മപ്പെടുത്തൽ',
];

const List<String> _familyKeywords = [
  // English
  'connect family',
  'connect my family',
  'pair family',
  'link family',
  'add family',
  'family qr',
  'connect son',
  'connect my son',
  'connect daughter',
  'connect my daughter',
  'pair son',
  'pair daughter',
  'link son',
  'link daughter',
  // Tamil
  'குடும்பத்தை இணை',
  'குடும்பம் இணை',
  'மகனை இணை',
  'மகளை இணை',
  // Hindi
  'परिवार जोड़',
  'परिवार कनेक्ट',
  'बेटे को जोड़',
  'बेटी को जोड़',
  'बेटा जोड़',
  'बेटी जोड़',
  // Kannada
  'ಕುಟುಂಬವನ್ನು ಜೋಡಿಸು',
  'ಕುಟುಂಬವನ್ನು ಜೋಡಿಸಿ',
  'ಕುಟುಂಬ ಜೋಡಿಸು',
  'ಮಗನನ್ನು ಜೋಡಿಸು',
  'ಮಗಳನ್ನು ಜೋಡಿಸು',
  // Telugu
  'కుటుంబాన్ని జత',
  'కుటుంబం కనెక్ట్',
  'కొడుకును జత',
  'కూతురును జత',
  // Malayalam
  'കുടുംബത്തെ ബന്ധിപ്പിക്ക',
  'മകനെ ബന്ധിപ്പിക്ക',
  'മകളെ ബന്ധിപ്പിക്ക',
];

/// Saarthi's own language and voice speed.
const List<String> _speechKeywords = [
  // English
  'change language',
  'switch language',
  'speak slower',
  'talk slower',
  'speak faster',
  'voice speed',
  // Tamil
  'மொழி மாற்று',
  'மொழியை மாற்று',
  'மெதுவாக பேசு',
  'மெதுவாகப் பேசு',
  'வேகமாக பேசு',
  // Hindi
  'भाषा बदल',
  'धीरे बोल',
  'धीमे बोल',
  'तेज़ बोल',
  // Kannada
  'ಭಾಷೆ ಬದಲಿಸಿ',
  'ಭಾಷೆ ಬದಲಿಸು',
  'ನಿಧಾನವಾಗಿ ಮಾತನಾಡಿ',
  'ನಿಧಾನವಾಗಿ ಮಾತಾಡು',
  // Telugu
  'భాష మార్చు',
  'భాష మార్చండి',
  'నెమ్మదిగా మాట్లాడు',
  'నెమ్మదిగా మాట్లాడండి',
  // Malayalam
  'ഭാഷ മാറ്റുക',
  'ഭാഷ മാറ്റൂ',
  'പതുക്കെ സംസാരിക്കൂ',
];

/// Guard so that the language of another app (e.g. "Change language in WhatsApp") goes to the backend.
const List<String> _externalAppMarkers = [
  'whatsapp',
  'youtube',
  'instagram',
  'chrome',
  'wifi',
  'wi-fi',
  'bluetooth',
  'notification',
  'notifications',
  'font',
  'brightness',
  'alarm',
  'camera',
  'gallery',
  'photos',
  'phone settings',
  'android settings',
];
