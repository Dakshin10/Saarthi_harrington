import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../../core/app_language.dart';
import '../../../core/conversation_language.dart';
import '../../../core/settings_store.dart';
import '../../../core/user_profile.dart';

/// First-run welcome, one question per screen, in this order.
enum WelcomeStage { language, name, nameConfirm, age, voice, speed, uiLanguage, summary }

/// Stages the user may skip: optional preferences keep their defaults.
const Set<WelcomeStage> kSkippableStages = {
  WelcomeStage.age,
  WelcomeStage.voice,
  WelcomeStage.speed,
  WelcomeStage.uiLanguage,
};

/// Stages the summary card can jump back to with "Edit".
const Set<WelcomeStage> kEditableStages = {
  WelcomeStage.language,
  WelcomeStage.name,
  WelcomeStage.age,
  WelcomeStage.voice,
  WelcomeStage.speed,
  WelcomeStage.uiLanguage,
};

/// Longest name kept; matches the old onboarding name field.
const int kMaxNameLength = 40;

/// Everything chosen so far. Immutable: every change returns a new draft.
@immutable
class WelcomeDraft {
  const WelcomeDraft({
    this.conversation = AppLanguage.en,
    this.uiLanguage = AppLanguage.en,
    this.uiSameAsConversation = false,
    this.heardName,
    this.name = '',
    this.age,
    this.voice = SaarthiSettings.defaultVoice,
    this.pace = SpeechPace.medium,
  });

  final AppLanguage conversation;
  final AppLanguage uiLanguage;
  final bool uiSameAsConversation;

  /// What speech recognition heard, shown for confirmation. Never saved as the name by itself.
  final String? heardName;

  /// The confirmed (or typed) name.
  final String name;
  final int? age;
  final String voice;
  final SpeechPace pace;

  /// The language the app's screens will use.
  AppLanguage get resolvedUi => uiSameAsConversation ? conversation : uiLanguage;

  WelcomeDraft copyWith({
    AppLanguage? conversation,
    AppLanguage? uiLanguage,
    bool? uiSameAsConversation,
    String? heardName,
    bool clearHeardName = false,
    String? name,
    int? age,
    bool clearAge = false,
    String? voice,
    SpeechPace? pace,
  }) =>
      WelcomeDraft(
        conversation: conversation ?? this.conversation,
        uiLanguage: uiLanguage ?? this.uiLanguage,
        uiSameAsConversation: uiSameAsConversation ?? this.uiSameAsConversation,
        heardName: clearHeardName ? null : (heardName ?? this.heardName),
        name: name ?? this.name,
        age: clearAge ? null : (age ?? this.age),
        voice: voice ?? this.voice,
        pace: pace ?? this.pace,
      );

  Map<String, Object?> toJson() => {
        'conversation': conversation.code,
        'ui': uiLanguage.code,
        'uiSame': uiSameAsConversation,
        'name': name,
        'age': age,
        'voice': voice,
        'pace': pace.name,
      };

  /// Unknown or missing fields fall back to defaults; a heard-but-unconfirmed name is not restored.
  factory WelcomeDraft.fromJson(Map<String, Object?> j) {
    final voice = j['voice'];
    final age = j['age'];
    return WelcomeDraft(
      conversation: AppLanguage.fromCode(j['conversation'] as String?),
      uiLanguage: AppLanguage.fromCode(j['ui'] as String?),
      uiSameAsConversation: j['uiSame'] == true,
      name: cleanName(j['name'] as String? ?? ''),
      age: age is int ? UserProfileStore.parseAge('$age') : null,
      voice: SaarthiSettings.voices.contains(voice) ? voice! as String : SaarthiSettings.defaultVoice,
      pace: SpeechPace.values.firstWhere((p) => p.name == j['pace'], orElse: () => SpeechPace.medium),
    );
  }
}

/// Where the flow is. [returnToSummary] is set when the user came from the summary's "Edit".
@immutable
class WelcomeState {
  const WelcomeState({
    this.stage = WelcomeStage.language,
    this.draft = const WelcomeDraft(),
    this.returnToSummary = false,
  });

  final WelcomeStage stage;
  final WelcomeDraft draft;
  final bool returnToSummary;

  /// 1-based step number for the progress bar.
  int get stepNumber => stage.index + 1;
  static int get stepCount => WelcomeStage.values.length;

  bool get canSkip => kSkippableStages.contains(stage);
  bool get canGoBack => stage != WelcomeStage.language;

  /// Whether "Continue" is allowed on this stage.
  bool get canAdvance => switch (stage) {
        WelcomeStage.name => (draft.heardName?.isNotEmpty ?? false) || draft.name.isNotEmpty,
        WelcomeStage.nameConfirm => draft.name.isNotEmpty,
        _ => true,
      };

  WelcomeState copyWith({WelcomeStage? stage, WelcomeDraft? draft, bool? returnToSummary}) => WelcomeState(
        stage: stage ?? this.stage,
        draft: draft ?? this.draft,
        returnToSummary: returnToSummary ?? this.returnToSummary,
      );

  Map<String, Object?> toJson() => {'stage': stage.name, 'draft': draft.toJson()};

  /// Resumes an interrupted run. The name screens restart at "What should I call you?" unless a
  /// name was already confirmed, so an unconfirmed transcription is never carried over.
  factory WelcomeState.fromJson(Map<String, Object?> j) {
    final rawDraft = j['draft'];
    final draft = rawDraft is Map<String, Object?> ? WelcomeDraft.fromJson(rawDraft) : const WelcomeDraft();
    var stage = WelcomeStage.values.firstWhere((s) => s.name == j['stage'], orElse: () => WelcomeStage.language);
    if (stage == WelcomeStage.nameConfirm) stage = WelcomeStage.name;
    if (stage.index > WelcomeStage.nameConfirm.index && draft.name.isEmpty) stage = WelcomeStage.name;
    return WelcomeState(stage: stage, draft: draft);
  }
}

/// Pure transitions. Each returns a new state, or the same state when the move is not allowed.
class WelcomeMachine {
  const WelcomeMachine._();

  static WelcomeState next(WelcomeState s) {
    if (!s.canAdvance) return s;
    if (s.returnToSummary && s.stage != WelcomeStage.name) {
      return s.copyWith(stage: WelcomeStage.summary, returnToSummary: false);
    }
    return switch (s.stage) {
      WelcomeStage.summary => s,
      // A heard name always goes to the confirmation screen first.
      WelcomeStage.name => s.copyWith(stage: WelcomeStage.nameConfirm),
      _ => s.copyWith(stage: WelcomeStage.values[s.stage.index + 1]),
    };
  }

  static WelcomeState back(WelcomeState s) {
    if (!s.canGoBack) return s;
    if (s.returnToSummary && s.stage != WelcomeStage.nameConfirm) {
      return s.copyWith(stage: WelcomeStage.summary, returnToSummary: false);
    }
    return s.copyWith(stage: WelcomeStage.values[s.stage.index - 1]);
  }

  /// Skips an optional preference, keeping its current (default) value.
  static WelcomeState skip(WelcomeState s) {
    if (!s.canSkip) return s;
    if (s.returnToSummary) return s.copyWith(stage: WelcomeStage.summary, returnToSummary: false);
    return s.copyWith(stage: WelcomeStage.values[s.stage.index + 1]);
  }

  /// From the summary, opens one preference; finishing it returns to the summary.
  static WelcomeState edit(WelcomeState s, WelcomeStage target) {
    if (s.stage != WelcomeStage.summary || !kEditableStages.contains(target)) return s;
    return s.copyWith(stage: target, returnToSummary: true);
  }

  /// Speech recognition result: shown for confirmation, never accepted silently.
  static WelcomeState heard(WelcomeState s, String raw) {
    final name = cleanName(raw);
    if (name.isEmpty) return s.copyWith(draft: s.draft.copyWith(clearHeardName: true));
    return s.copyWith(draft: s.draft.copyWith(heardName: name), stage: WelcomeStage.nameConfirm);
  }

  /// "Yes, that's right" on the confirmation screen.
  static WelcomeState confirmHeard(WelcomeState s) {
    final heard = s.draft.heardName;
    if (s.stage != WelcomeStage.nameConfirm || heard == null || heard.isEmpty) return s;
    return next(s.copyWith(draft: s.draft.copyWith(name: heard, clearHeardName: true)));
  }

  /// A typed or edited name; it is what the user wrote, so it counts as confirmed.
  static WelcomeState typedName(WelcomeState s, String raw) {
    final name = cleanName(raw);
    if (name.isEmpty) return s;
    final named = s.copyWith(
      draft: s.draft.copyWith(name: name, clearHeardName: true),
      stage: WelcomeStage.nameConfirm,
    );
    return next(named);
  }

  static WelcomeState update(WelcomeState s, WelcomeDraft Function(WelcomeDraft) change) =>
      s.copyWith(draft: change(s.draft));
}

/// Tidies a heard or typed name: drops "my name is", punctuation and extra spaces.
String cleanName(String raw) {
  var t = raw.trim().replaceAll(RegExp(r'\s+'), ' ');
  t = t.replaceFirst(RegExp(r"^(my name is|my name's|i am|i'm|call me|this is|it's|it is)\s+", caseSensitive: false), '');
  t = t.replaceAll(RegExp(r'[.,!?;:"“”।॥]+'), '').trim();
  if (t.length > kMaxNameLength) t = t.substring(0, kMaxNameLength).trim();
  return t;
}

/// SharedPreferences keys for the welcome flow.
const String kWelcomeDoneKey = 'welcome_done_v1';
const String kWelcomeProgressKey = 'welcome_progress_v1';

/// Saves and restores progress, and writes the final choices to the app's real stores.
class WelcomeStore {
  const WelcomeStore._();

  static Future<bool> isDone() async {
    try {
      return (await SharedPreferences.getInstance()).getBool(kWelcomeDoneKey) ?? false;
    } catch (_) {
      return false;
    }
  }

  static Future<WelcomeState?> loadProgress() async {
    try {
      final raw = (await SharedPreferences.getInstance()).getString(kWelcomeProgressKey);
      if (raw == null) return null;
      final decoded = jsonDecode(raw);
      return decoded is Map<String, Object?> ? WelcomeState.fromJson(decoded) : null;
    } catch (_) {
      return null;
    }
  }

  static Future<void> saveProgress(WelcomeState s) async {
    try {
      await (await SharedPreferences.getInstance()).setString(kWelcomeProgressKey, jsonEncode(s.toJson()));
    } catch (_) {}
  }

  /// Applies the speaking language right away (it decides how Saarthi talks during the flow).
  static Future<void> applyConversation(AppLanguage lang) => conversationLanguage.setLanguage(lang);

  /// Applies voice and speed right away, so a preview plays exactly what was picked.
  static Future<void> applyVoice({required String voice, required SpeechPace pace}) =>
      SettingsStore.save(SettingsStore.current.value.copyWith(voice: voice, speechRate: pace.rate));

  /// Writes every choice, marks the welcome done and drops the saved progress.
  static Future<void> commit(WelcomeDraft d) async {
    await conversationLanguage.setLanguage(d.conversation);
    await appLanguage.setLanguage(d.resolvedUi);
    await applyVoice(voice: d.voice, pace: d.pace);
    await UserProfileStore.save(UserProfile(name: d.name, age: d.age));
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool(kWelcomeDoneKey, true);
      await prefs.remove(kWelcomeProgressKey);
    } catch (_) {}
  }
}
