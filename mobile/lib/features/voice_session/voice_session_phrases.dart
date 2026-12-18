/// Word rules of the voice conversation: goodbyes, unfinished sentences, first sentence.
library;

final RegExp _trailingPunctuation = RegExp(r'[.,!?;:।…]+$');

final RegExp _farewell = RegExp(
  r'^(?:'
  r'stop|bye|bye bye|goodbye|good bye|exit|quit|close|done|nothing|nothing else|'
  r"that's all|thats all|that is all|no thanks|no thank you|thank you|thanks|"
  r'thank you,? enough|enough|all done|'
  r'போதும்|நன்றி|நன்றி,? போதும்|நிறுத்து|பை|போதும்,? நன்றி|வேறொன்றுமில்லை|'
  r'बस|धन्यवाद|धन्यवाद,? बस|बंद करो|अलविदा|बाय|कुछ नहीं|काफ़ी है|'
  r'ಸಾಕು|ಧನ್ಯವಾದ|ಧನ್ಯವಾದ,? ಸಾಕು|ನಿಲ್ಲಿಸಿ|ಬೈ|ಬೇರೆ ಏನೂ ಇಲ್ಲ|' // NEEDS NATIVE REVIEW
  r'చాలు|ధన్యవాదాలు|ధన్యవాదాలు,? చాలు|ఆపండి|బై|ఇంకేం లేదు|' // NEEDS NATIVE REVIEW
  r'മതി|നന്ദി|നന്ദി,? മതി|നിർത്തൂ|ബൈ|വേറെ ഒന്നുമില്ല' // NEEDS NATIVE REVIEW
  r')$',
  caseSensitive: false,
);

/// Whole last words only. "turn it on" and "zoom in" are complete, so bare "on" / "in" are not here.
final RegExp _unfinishedTail = RegExp(
  r'(?:^|\s)(?:'
  r'i want to|i would like to|want to|need to|trying to|how to|how do i|in the|on the|to the|for the|and|or|my|the|'
  r'எனக்கு|மற்றும்|அப்புறம்|'
  r'मुझे|मुझको|और फिर|'
  r'ನನಗೆ|ಮತ್ತು|' // NEEDS NATIVE REVIEW
  r'నాకు|మరియు|' // NEEDS NATIVE REVIEW
  r'എനിക്ക്' // NEEDS NATIVE REVIEW
  r')$',
  caseSensitive: false,
);

const int _maxUnfinishedWords = 6;

String _clean(String raw) => raw.trim().replaceAll(_trailingPunctuation, '').trim();

/// "stop", "bye", "that's all" in six languages; only when nothing else was said.
bool isFarewell(String raw) => _farewell.hasMatch(_clean(raw).toLowerCase());

/// The person probably stopped mid-sentence ("I want to").
bool looksUnfinished(String raw) {
  final cleaned = _clean(raw);
  if (cleaned.isEmpty || cleaned.split(RegExp(r'\s+')).length > _maxUnfinishedWords) return false;
  return _unfinishedTail.hasMatch(cleaned);
}

/// First sentence of [raw], so a guide start shows one calm line.
String firstSentence(String raw) {
  final text = raw.trim().replaceAll(RegExp(r'\s+'), ' ');
  return RegExp(r'^.+?[.!?।](?=\s|$)').firstMatch(text)?.group(0) ?? text;
}
