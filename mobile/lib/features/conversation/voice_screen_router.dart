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
  if (!_externalAppMarkers.any(text.contains) && _settingsKeywords.any(text.contains)) {
    return VoiceScreenTarget.settings;
  }
  return null;
}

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

const List<String> _settingsKeywords = [
  // English
  'settings',
  'change language',
  'switch language',
  'speak slower',
  'talk slower',
  'speak faster',
  'voice speed',
  // Tamil
  'அமைப்புகள்',
  'செட்டிங்ஸ்',
  'மொழி மாற்று',
  'மொழியை மாற்று',
  'மெதுவாக பேசு',
  'மெதுவாகப் பேசு',
  'வேகமாக பேசு',
  // Hindi
  'सेटिंग्स',
  'सेटिंग खोल',
  'भाषा बदल',
  'धीरे बोल',
  'धीमे बोल',
  'तेज़ बोल',
  // Kannada
  'ಸೆಟ್ಟಿಂಗ್ಸ್',
  'ಭಾಷೆ ಬದಲಿಸಿ',
  'ಭಾಷೆ ಬದಲಿಸು',
  'ನಿಧಾನವಾಗಿ ಮಾತನಾಡಿ',
  'ನಿಧಾನವಾಗಿ ಮಾತಾಡು',
  // Telugu
  'సెట్టింగ్స్',
  'భాష మార్చు',
  'భాష మార్చండి',
  'నెమ్మదిగా మాట్లాడు',
  'నెమ్మదిగా మాట్లాడండి',
  // Malayalam
  'സെറ്റിംഗ്സ്',
  'ഭാഷ മാറ്റുക',
  'ഭാഷ മാറ്റൂ',
  'പതുക്കെ സംസാരിക്കൂ',
];

/// Guard so external-app guides (e.g. "Open WhatsApp settings" or "phone settings") go to the backend.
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
