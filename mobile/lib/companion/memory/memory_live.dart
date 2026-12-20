import 'package:flutter/material.dart';

import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/conversation_language.dart';
import '../../core/saarthi_bridge.dart';
import '../companion_bridge.dart';
import 'memory_bridge.dart';
import 'memory_intercept.dart';

/// The memory intercept wired to the phone: spoken lines, a yes/no dialog, the native store.
MemoryIntercept liveMemoryIntercept(BuildContext context, {void Function(String line)? show}) {
  Future<String> line(String key, Map<String, String> vars) async =>
      await CompanionBridge.getLine(key, conversationLanguage.value.code, vars) ?? '';

  Future<void> say(String key, Map<String, String> vars) async {
    final text = await line(key, vars);
    if (text.isEmpty) return;
    if (show == null) return SaarthiBridge.speak(text, conversationLanguage.value.code);
    show(text);
    await SaarthiBridge.speakAndWait(text, conversationLanguage.value.code);
  }

  return MemoryIntercept(
    resolve: MemoryBridge.resolve,
    dial: MemoryBridge.dial,
    lastCreated: MemoryBridge.lastCreated,
    forget: MemoryBridge.forget,
    people: MemoryBridge.people,
    save: (name, relation) async =>
        await MemoryBridge.savePerson(name: name, relation: relation, source: 'senior_voice') != null,
    canSearchContacts: () => ActionMode.active,
    say: say,
    confirm: (key, vars) async {
      final text = await line(key, vars);
      if (!context.mounted || text.isEmpty) return false;
      return confirmMemoryDialog(context, text, () => SaarthiBridge.speak(text, conversationLanguage.value.code));
    },
  );
}

/// Yes/no for "Shall I forget …?"; only an explicit tap on Yes counts.
Future<bool> confirmMemoryDialog(BuildContext context, String spokenLine, Future<void> Function() speak) async {
  final lang = appLanguage.value;
  final speaking = speak();
  final yes = await showDialog<bool>(
    context: context,
    barrierDismissible: false,
    builder: (ctx) => AlertDialog(
      key: const Key('memory_forget_dialog'),
      content: Text(spokenLine, style: Theme.of(ctx).textTheme.titleLarge),
      actions: [
        TextButton(
          key: const Key('memory_forget_no'),
          onPressed: () => Navigator.of(ctx).pop(false),
          child: Text(pickLang(lang, en: 'No, keep it', ta: 'வேண்டாம், வைத்திருங்கள்', hi: 'नहीं, रहने दें', kn: 'ಬೇಡ, ಇರಲಿ', te: 'వద్దు, ఉంచండి', ml: 'വേണ്ട, ഇരിക്കട്ടെ')),
        ),
        FilledButton(
          key: const Key('memory_forget_yes'),
          onPressed: () => Navigator.of(ctx).pop(true),
          child: Text(pickLang(lang, en: 'Yes, forget it', ta: 'ஆம், மறந்துவிடு', hi: 'हाँ, भूल जाओ', kn: 'ಹೌದು, ಮರೆತುಬಿಡಿ', te: 'అవును, మర్చిపోండి', ml: 'ശരി, മറന്നേക്കൂ')),
        ),
      ],
    ),
  );
  await speaking;
  return yes == true;
}
