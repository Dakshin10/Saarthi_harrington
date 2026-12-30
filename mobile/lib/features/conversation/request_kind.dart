/// Is this a task for the phone, or a question to answer in words?
class RequestKind {
  const RequestKind._();

  static final RegExp _greeting = RegExp(
    r"^\s*(?:(?:hey|hi+|hello|hallo|ok|okay|good (?:morning|afternoon|evening)|vanakkam|namaste|namaskaram?|"
    r"வணக்கம்|ஹலோ|नमस्ते|हेलो|हैलो|ನಮಸ್ಕಾರ|ಹಲೋ|నమస్కారం|హలో|നമസ്കാരം|ഹലോ)(?:\s+there)?(?:\s+(?:saarthi|sarathi|sarthi|சாரதி|सारथी))?"
    r"|saarthi|sarathi|sarthi)(?=[\s,.!:;-])[\s,.!:;-]+",
    caseSensitive: false,
  );

  static final RegExp _name = RegExp(r'^(?:saarthi|sarathi|sarthi|சாரதி|सारथी|there)\W*$', caseSensitive: false);

  static final RegExp _asks = RegExp(
    r"^\s*(what|who|whom|whose|why|when|which|tell me|is|are|am|was|were|does|did|hello|hi|hey|thanks?|thank you)\b|\?\s*$",
    caseSensitive: false,
  );

  static final RegExp _howTo = RegExp(r'\bhow (do|can|to|should)\b|\bwhere\b|\bshow me\b|\b(can|could|will|would) you\b', caseSensitive: false);

  /// "Turn on Bluetooth?" is a request, whatever the voice made of the last word.
  static final RegExp _actionWord = RegExp(
    r'^\s*(?:please\s+|kindly\s+)?(?:turn|switch|open|close|start|stop|launch|go|set|make|show|play|watch|search|find|look up|call|dial|ring|phone|'
    r'send|message|text|write|draft|compose|email|mail|book|order|take|click|tap|press|type|add|create|delete|remove|change|increase|decrease|'
    r'raise|lower|reduce|enable|disable|connect|install|update|calculate|check|read|help me|put|save|share|scan|pay|recharge|remind)\b',
    caseSensitive: false,
  );

  /// Only the phone itself knows this, and it has a page that shows it.
  static final RegExp _aboutThisPhone = RegExp(
    r'\bandroid version\b|\bversion of android\b|\b(?:my|this|the) (?:phone|mobile|device|battery|storage|screen|ringtone|wi-?\s?fi|internet|'
    r'bluetooth|hotspot|location|alarms?|volume|brightness|torch|flashlight|sim|settings?|contacts?|photos?|messages?|calls?|apps?)\b|'
    r'\b(?:battery|storage|space|memory) (?:left|free|full|used|level|percentage)\b|'
    r'\b(?:bluetooth|wi-?\s?fi|hotspot|location|dark mode|do not disturb|airplane mode|flight mode|battery saver|torch|flashlight) (?:on|off|connected|working)\b',
    caseSensitive: false,
  );

  /// The request without "Hey," or "Hello Saarthi," before it. A greeting alone stays as it is.
  static String withoutGreeting(String text) {
    final rest = text.replaceFirst(_greeting, '').trim();
    return rest.isEmpty || _name.hasMatch(rest) ? text : rest;
  }

  /// A new task, not the answer to the question Saarthi just asked with these [offered] choices.
  static bool startsNew(String text, List<String> offered) {
    final said = withoutGreeting(text).toLowerCase();
    if (!_actionWord.hasMatch(said) || said.split(RegExp(r'\s+')).length < 2) return false;
    return !offered.any((o) => o.trim().isNotEmpty && said.contains(o.trim().toLowerCase()));
  }

  /// A general question ("what is the time in London") or small talk: not a task to show.
  static bool justAsks(String text) {
    final said = withoutGreeting(text);
    if (_actionWord.hasMatch(said) || _howTo.hasMatch(said) || _aboutThisPhone.hasMatch(said)) return false;
    return _asks.hasMatch(said);
  }
}
