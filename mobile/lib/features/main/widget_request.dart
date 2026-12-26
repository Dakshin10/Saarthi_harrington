import '../../core/app_language.dart';
import '../../core/widget_tap.dart';

/// The shortcuts on the home screen widget: the question Saarthi asks, and how a short answer
/// ("YouTube") becomes a full request ("Open YouTube"). kn / te / ml: NEEDS NATIVE REVIEW.

/// What Saarthi asks after a shortcut; null when it only listens.
String? widgetQuestion(WidgetAction action, AppLanguage lang) => switch (action) {
      WidgetAction.talk => null,
      WidgetAction.openApp => pickLang(lang,
          en: 'Which app should I open?',
          ta: 'எந்த ஆப்பைத் திறக்க வேண்டும்?',
          hi: 'कौन सा ऐप खोलूँ?',
          kn: 'ಯಾವ ಆ್ಯಪ್ ತೆರೆಯಬೇಕು?',
          te: 'ఏ యాప్ తెరవాలి?',
          ml: 'ഏത് ആപ്പ് തുറക്കണം?'),
      WidgetAction.message => pickLang(lang,
          en: 'Who should I message, and what should I say?',
          ta: 'யாருக்குச் செய்தி அனுப்ப வேண்டும், என்ன சொல்ல வேண்டும்?',
          hi: 'किसे संदेश भेजूँ, और क्या लिखूँ?',
          kn: 'ಯಾರಿಗೆ ಸಂದೇಶ ಕಳುಹಿಸಬೇಕು, ಏನು ಹೇಳಬೇಕು?',
          te: 'ఎవరికి సందేశం పంపాలి, ఏమి చెప్పాలి?',
          ml: 'ആർക്കാണ് സന്ദേശം അയക്കേണ്ടത്, എന്ത് പറയണം?'),
      WidgetAction.call => pickLang(lang,
          en: 'Who do you want to call?',
          ta: 'யாரை அழைக்க வேண்டும்?',
          hi: 'आप किसे कॉल करना चाहते हैं?',
          kn: 'ಯಾರಿಗೆ ಕರೆ ಮಾಡಬೇಕು?',
          te: 'ఎవరికి కాల్ చేయాలి?',
          ml: 'ആരെയാണ് വിളിക്കേണ്ടത്?'),
      WidgetAction.event => pickLang(lang,
          en: 'What is the event, and when?',
          ta: 'என்ன நிகழ்வு, எப்போது?',
          hi: 'कौन सा इवेंट है, और कब?',
          kn: 'ಯಾವ ಈವೆಂಟ್, ಯಾವಾಗ?',
          te: 'ఏ ఈవెంట్, ఎప్పుడు?',
          ml: 'എന്താണ് ഇവന്റ്, എപ്പോൾ?'),
    };

/// The full request for [answer]. One that already is a request ("Turn on Bluetooth") stays as said.
String widgetRequest(WidgetAction action, String answer, AppLanguage lang) {
  final said = answer.trim();
  if (said.isEmpty || action == WidgetAction.talk || _isRequest(action, said, lang)) return said;
  final short = said.replaceAll(RegExp(r'[.!?।]+$'), '').trim();
  if (short.isEmpty) return said;
  return lang == AppLanguage.en ? _english(action, short) : _indian(action, short, lang);
}

RegExp _re(String pattern) => RegExp(pattern, caseSensitive: false);

final _polite = _re(r'^(?:please|can you|could you|will you|i want to|i need to|help me)\s+\S');
final _question = _re(r'^(?:what|how|why|when|where|who)\s+(?:is|are|do|does|did|can|to|much|many|will|should)\b');
final _startsLikeRequest = _re(
    r'^(?:open|launch|start|show|turn|switch|set|call|dial|ring|phone|message|text|send|tell|say|ask|whatsapp|add|'
    r'create|schedule|remind|play|search|find|make|book|order|take|go|enable|disable|increase|decrease|raise|lower|'
    r'mute|stop|close|check|read|write|email)\s+\S');

/// "Call with Ravi tomorrow" names an event, so fewer words count as a request there.
final _startsLikeRequestForEvent =
    _re(r'^(?:open|launch|show|turn|switch|set|add|create|schedule|remind|play|enable|disable)\s+\S');

/// Apps whose names begin like a request.
final _appName = _re(r'^(?:google\s+)?(?:play\s?(?:store|games|books|music)|find\s?(?:my\b.*|hub)|call of duty.*|'
    r'book\s?my\s?show|make\s?my\s?trip|phone\s?pe|phone\s?pay|go\s?ibibo|go\s?daddy)(?:\s+app)?[.!?]*$');

/// Verbs that end a request in the other languages.
final Map<AppLanguage, RegExp> _verbs = {
  AppLanguage.ta: _re('திற|அழை|கால் (?:செய்|பண்ணு)|போன் (?:செய்|பண்ணு)|கூப்பிடு|அனுப்பு|சேர்|போடு|ஆன் |ஆஃப் |இயக்கு|அணை|'
      'காட்டு|சொல்|பெரிதாக்கு'),
  AppLanguage.hi: _re('खोल|भेज|जोड़|चालू|बंद कर|दिखा|चला(?:ओ|इए)|लगा(?:ओ|इए)|बता(?:ओ|इए)|बढ़ा|घटा|'
      r'(?:करो|कर दो|करें|कीजिए|करिए)[।.!]*$'),
  AppLanguage.kn: _re(r'ತೆರೆ|ಕಳುಹಿಸಿ|ಸೇರಿಸಿ|ತೋರಿಸಿ|ಹಾಕಿ|ಹೇಳಿ|ಮಾಡಿ[.!]*$'),
  AppLanguage.te: _re(r'తెరవ|తెరువు|పంపండి|పంపు|చేర్చ|చూపించ|పెట్టండి|చెప్పండి|(?:చేయండి|చెయ్యండి|చెయ్యి)[.!]*$'),
  AppLanguage.ml: _re(r'തുറക്ക|വിളിക്ക|അയക്ക|അയയ്ക്ക|ചേർക്ക|കാണിക്ക|വെക്ക|പറയ|(?:ചെയ്യൂ|ചെയ്യുക)[.!]*$'),
};

bool _isRequest(WidgetAction action, String said, AppLanguage lang) {
  if (action == WidgetAction.openApp && _appName.hasMatch(said)) return false;
  final starts = action == WidgetAction.event ? _startsLikeRequestForEvent : _startsLikeRequest;
  return _polite.hasMatch(said) ||
      _question.hasMatch(said) ||
      starts.hasMatch(said) ||
      (_verbs[lang]?.hasMatch(said) ?? false);
}

String _english(WidgetAction action, String said) => switch (action) {
      WidgetAction.talk => said,
      WidgetAction.openApp => 'Open $said',
      WidgetAction.call => 'Call ${_withoutTo(said)}',
      WidgetAction.message => _englishMessage(_withoutTo(said)),
      // "called" would end up in the event's name.
      WidgetAction.event => 'Add an event ${said.replaceFirst(_eventLeadIn, '')}',
    };

String _withoutTo(String said) => said.replaceFirst(_re(r'^to\s+'), '');

final _eventLeadIn = _re(r"^(?:(?:it['’]s|it is|the event is|this is)\s+)?(?:an?\s+)?"
    r'(?:event\s+)?(?:(?:called|named|titled)\s+)?');

final _messageAfterWord = _re(r'^(.{1,60}?)(?:\s*[,:]\s*(?:that\s+|saying\s+)?|\s+(?:that|saying)\s+)(.+)$');

/// "Ravi I'm at home": the message begins where a sentence begins.
final _messageAfterName = _re(r"^((?:my\s+)?[^\s,]+)\s+((?:i|i['’]\w+|we|we['’]\w+|you|please|can|will|are|is|what|"
    r"when|where|how|happy|good|hello|hi|thanks?|sorry|come|don['’]t|it['’]s|yes|no|okay|ok)\b.*)$");

String _englishMessage(String said) {
  final parts = _messageAfterWord.firstMatch(said) ?? _messageAfterName.firstMatch(said);
  return parts == null ? 'Message $said' : 'Message ${parts[1]!.trim()} saying ${parts[2]!.trim()}';
}

/// "To" in each language: what is added to a name, and how a name that already has it ends.
typedef _To = ({String add, RegExp has});

final Map<AppLanguage, _To> _to = {
  AppLanguage.ta: (add: 'க்கு', has: _re(r'^(\S+(?:\s\S+)??(?:க்கு|கிட்ட|யிடம்|ரிடம்))(?:\s+(.+))?$')),
  AppLanguage.hi: (add: ' को', has: _re(r'^(.+?\sको)(?:\s+(.+))?$')),
  AppLanguage.kn: (add: 'ಗೆ', has: _re(r'^(\S+(?:\s\S+)??ಗೆ)(?:\s+(.+))?$')),
  AppLanguage.te: (add: 'కి', has: _re(r'^(\S+(?:\s\S+)??(?:కి|కు))(?:\s+(.+))?$')),
  AppLanguage.ml: (add: 'ക്ക്', has: _re(r'^(\S+(?:\s\S+)??(?:ക്ക്|ന്|നോട്|യോട്))(?:\s+(.+))?$')),
};

String _indian(WidgetAction action, String said, AppLanguage lang) {
  String pick(String ta, String hi, String kn, String te, String ml) =>
      pickLang(lang, en: said, ta: ta, hi: hi, kn: kn, te: te, ml: ml);
  switch (action) {
    case WidgetAction.talk:
      return said;
    case WidgetAction.openApp:
      return pick('$said திற', '$said खोलो', '$said ತೆರೆಯಿರಿ', '$said తెరవండి', '$said തുറക്കൂ');
    case WidgetAction.event:
      // The server only takes an English lead-in off the event's name, so Tamil and Hindi use one:
      // with "காலண்டரில் ... சேர்" those words ended up in the calendar.
      return pick('Add an event $said', 'Add an event $said', 'ಕ್ಯಾಲೆಂಡರ್‌ಗೆ $said ಸೇರಿಸಿ',
          'క్యాలెండర్‌లో $said చేర్చండి', 'കലണ്ടറിൽ $said ചേർക്കൂ');
    case WidgetAction.call:
      final who = _split(said, lang).who;
      return pick('$who கால் செய்', '$who कॉल करो', '$who ಕರೆ ಮಾಡಿ', '$who కాల్ చేయండి', '$who കോൾ ചെയ്യൂ');
    case WidgetAction.message:
      final (:who, :text) = _split(said, lang);
      final send = pick('செய்தி அனுப்பு', 'मैसेज भेजो', 'ಸಂದೇಶ ಕಳುಹಿಸಿ', 'సందేశం పంపండి', 'സന്ദേശം അയക്കൂ');
      return text == null ? '$who $send' : '$who $send: $text';
  }
}

/// The person with "to" in place, and what to tell them if that was said too.
({String who, String? text}) _split(String said, AppLanguage lang) {
  final to = _to[lang]!;
  final comma = RegExp(r'^([^,:]{1,60})[,:]\s*(.+)$').firstMatch(said);
  if (comma != null) return (who: _split(comma[1]!.trim(), lang).who, text: comma[2]!.trim());
  final given = to.has.firstMatch(said);
  return given == null ? (who: '$said${to.add}', text: null) : (who: given[1]!, text: given[2]);
}
