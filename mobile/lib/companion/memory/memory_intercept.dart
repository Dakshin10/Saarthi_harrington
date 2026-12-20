import 'memory_bridge.dart';

/// What the chat screen should do after memory looked at an utterance.
class MemoryOutcome {
  const MemoryOutcome._(this.handled, this.rewrite);

  /// Not about memory: send the utterance on as usual.
  static const pass = MemoryOutcome._(false, null);

  /// Memory answered on the phone; nothing is sent to the server.
  static const done = MemoryOutcome._(true, null);

  /// Send this instead (a WhatsApp call guide with the contact's name, no number).
  factory MemoryOutcome.send(String text) => MemoryOutcome._(true, text);

  final bool handled;
  final String? rewrite;
}

/// Memory M1.4/M1.5 on the phone, before anything goes to the server: "call my son" opens the
/// dialer pre-filled (never an automatic call), "WhatsApp call my son" becomes the existing
/// guided WhatsApp call, "forget that" deletes the newest remembered item after a yes.
class MemoryIntercept {
  MemoryIntercept({
    required this.resolve,
    required this.dial,
    required this.lastCreated,
    required this.forget,
    required this.confirm,
    required this.say,
    this.people = _nobody,
    this.save = _notSaved,
    this.canSearchContacts = _no,
  });

  static Future<List<(String, String?)>> _nobody() async => const [];
  static Future<bool> _notSaved(String name, String relation) async => false;
  static bool _no() => false;

  final Future<MemoryResolution?> Function(String utterance) resolve;
  final Future<bool> Function(String phone) dial;
  final Future<(int, String)?> Function() lastCreated;
  final Future<bool> Function(int id) forget;

  /// Everyone remembered, as (name, relation).
  final Future<List<(String, String?)>> Function() people;
  final Future<bool> Function(String name, String relation) save;

  /// True when Saarthi may look a person up in Contacts itself (Action mode).
  final bool Function() canSearchContacts;

  /// Speaks the line for [key] with [vars] and asks yes/no; true only on an explicit yes.
  final Future<bool> Function(String key, Map<String, String> vars) confirm;
  final Future<void> Function(String key, Map<String, String> vars) say;

  static final List<RegExp> _forgetPhrases = [
    RegExp(r"^\s*(please\s+)?forget\s+(that|it|this|what i (just )?said)\b", caseSensitive: false),
    RegExp(r'(அதை|இதை)?\s*மறந்து(விடு|டு|விடுங்க)'),
    RegExp(r'\b(adha|atha|idha)?\s*mara(n)?(dh|th)u?(du|vidu|idu)\b', caseSensitive: false),
    RegExp(r'(वो|यह|ये|इसे|उसे)?\s*भूल\s*जा(ओ|इए)'),
    RegExp(r'\bbh?(oo|u)l\s+ja(o|iye)\b', caseSensitive: false),
    // KN / TE / ML (NEEDS NATIVE REVIEW)
    RegExp(r'(ಅದನ್ನು|ಇದನ್ನು)?\s*ಮರೆತು(ಬಿಡಿ|ಬಿಡು)'),
    RegExp(r'(అది|దాన్ని|దీన్ని)?\s*మర్చిపో(ండి|వు|)'),
    RegExp(r'(അത്|ഇത്)?\s*മറന്നേക്ക(ൂ|്)|മറന്നുകള(യൂ|ഞ്ഞേക്കൂ)'),
  ];

  static bool isForgetRequest(String text) => _forgetPhrases.any((r) => r.hasMatch(text));

  static final RegExp _callWord = RegExp(
    r'\b(call|phone|ring|dial|kupidu|koopidu|lagao)|கூப்பிடு|கால்|போன்|फोन|फ़ोन|कॉल|लगाओ|ಕರೆ|ಕಾಲ್|ಫೋನ್|కాల్|ఫోన్|ఫోను|కాల్ చేయ|വിളിക്ക|കോൾ|ഫോൺ',
    caseSensitive: false,
  );

  static const _relations = {
    'son': 'son',
    'daughter': 'daughter',
    'grandson': 'grandson',
    'granddaughter': 'granddaughter',
    'nephew': 'nephew',
    'niece': 'niece',
    'wife': 'spouse',
    'husband': 'spouse',
  };
  static final String _relationWords = _relations.keys.join('|');
  static final RegExp _myPerson = RegExp('\\bmy\\s+($_relationWords)\\b', caseSensitive: false);

  /// "Remember my son is Nihil Mukkesh", "My son's name is Nihil".
  static final RegExp _remember = RegExp(
    '^\\s*(?:please\\s+)?(?:(?:remember|save)\\s+(?:that\\s+)?my\\s+($_relationWords)(?:[\'’]?s\\s+name)?\\s+(?:is|as)'
    '|my\\s+($_relationWords)[\'’]?s\\s+name\\s+is)'
    r"\s+(?:called\s+|named\s+)?([\p{L}\p{M}][\p{L}\p{M}.'’-]*(?:\s+[\p{L}\p{M}][\p{L}\p{M}.'’-]*){0,3}?)\s*[.!]*\s*$",
    caseSensitive: false,
    unicode: true,
  );

  /// Cheap check on the Dart side so ordinary questions never wait on the native store.
  static bool mightHandle(String text) => isForgetRequest(text) || _callWord.hasMatch(text) || _myPerson.hasMatch(text);

  Future<MemoryOutcome> handle(String utterance) async {
    if (isForgetRequest(utterance)) return _forgetThat();
    final remembered = _remember.firstMatch(utterance);
    if (remembered != null) return _rememberPerson(remembered);
    final r = await resolve(utterance);
    if (r == null) return _withSavedName(utterance);
    if (r.kind == 'ambiguous') {
      await say('memory.ambiguous', {'a': r.name, 'b': r.other ?? ''});
      return MemoryOutcome.done;
    }
    if (r.whatsapp) return MemoryOutcome.send('Make a WhatsApp video call to ${r.name}');
    final phone = r.phone;
    if (r.kind != 'resolved' || phone == null) {
      if (canSearchContacts()) return MemoryOutcome.send('Call ${r.name}');
      await say('memory.no_number', {'person': r.name});
      return MemoryOutcome.done;
    }
    if (await dial(phone)) {
      await say('memory.dialing', {'person': r.name});
      return MemoryOutcome.done;
    }
    return MemoryOutcome.pass;
  }

  Future<MemoryOutcome> _rememberPerson(RegExpMatch m) async {
    final relation = _relations[(m.group(1) ?? m.group(2)!).toLowerCase()]!;
    final name = m.group(3)!.replaceFirst(RegExp(r'[.\s]+$'), '');
    if (!await save(name, relation)) return MemoryOutcome.pass;
    await say('memory.person_saved', {'person': name});
    return MemoryOutcome.done;
  }

  /// "Tell my son I reached" becomes "Tell Nihil I reached" when exactly one son is remembered.
  Future<MemoryOutcome> _withSavedName(String utterance) async {
    final said = _myPerson.firstMatch(utterance);
    if (said == null) return MemoryOutcome.pass;
    final relation = _relations[said.group(1)!.toLowerCase()];
    final names = {for (final (name, r) in await people()) if (r == relation) name};
    if (names.isEmpty) return MemoryOutcome.pass;
    if (names.length > 1) {
      await say('memory.ambiguous', {'a': names.first, 'b': names.elementAt(1)});
      return MemoryOutcome.done;
    }
    return MemoryOutcome.send(utterance.replaceRange(said.start, said.end, names.single));
  }

  Future<MemoryOutcome> _forgetThat() async {
    final last = await lastCreated();
    if (last == null) {
      await say('memory.nothing_to_forget', const {});
      return MemoryOutcome.done;
    }
    final (id, name) = last;
    if (await confirm('memory.forget.confirm', {'item': name}) && await forget(id)) {
      await say('memory.forgot', const {});
    }
    return MemoryOutcome.done;
  }
}
