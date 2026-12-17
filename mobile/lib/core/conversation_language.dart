import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app_language.dart';

/// The language Saarthi speaks and listens in (TTS, speech recognition, the guide session and the
/// AI replies). Kept apart from [appLanguage], which only sets the language of the app's screens:
/// someone can talk to Saarthi in Tamil and still read the app in English.
class ConversationLanguageController extends ValueNotifier<AppLanguage> {
  ConversationLanguageController() : super(AppLanguage.en);

  static const prefKey = 'saarthi_conversation_language';

  /// The key [AppLanguageController] saves the screen language under. Before the two languages were
  /// split, that one value drove both, so an install without its own conversation language keeps
  /// speaking the language it already used.
  static const legacyKey = 'saarthi_language';

  Future<void> loadSaved() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      value = AppLanguage.fromCode(prefs.getString(prefKey) ?? prefs.getString(legacyKey));
    } catch (_) {
      // Storage unavailable (widget tests without mocks): keep English.
    }
  }

  Future<void> setLanguage(AppLanguage lang) async {
    value = lang;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(prefKey, lang.code);
    } catch (_) {
      // Storage unavailable: the choice still applies for this run.
    }
  }
}

final ConversationLanguageController conversationLanguage = ConversationLanguageController();
