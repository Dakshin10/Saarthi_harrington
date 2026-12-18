import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/conversation_language.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/core/user_profile.dart';
import 'package:saarthi/features/onboarding/welcome/welcome_machine.dart';

WelcomeState at(WelcomeStage stage, {WelcomeDraft draft = const WelcomeDraft(name: 'Asha')}) =>
    WelcomeState(stage: stage, draft: draft);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    conversationLanguage.value = AppLanguage.en;
  });

  group('transitions', () {
    test('next walks every stage in order, from language to summary', () {
      var s = const WelcomeState(draft: WelcomeDraft(name: 'Asha'));
      final seen = <WelcomeStage>[s.stage];
      while (s.stage != WelcomeStage.summary) {
        s = WelcomeMachine.next(s);
        seen.add(s.stage);
      }
      expect(seen, WelcomeStage.values);
      expect(WelcomeMachine.next(s).stage, WelcomeStage.summary, reason: 'summary is the end');
    });

    test('name cannot be passed without a heard or typed name', () {
      final s = at(WelcomeStage.name, draft: const WelcomeDraft());
      expect(s.canAdvance, isFalse);
      expect(identical(WelcomeMachine.next(s), s), isTrue);
    });

    test('a heard name goes to confirmation and is not accepted until confirmed', () {
      final s = WelcomeMachine.heard(at(WelcomeStage.name, draft: const WelcomeDraft()), 'My name is Meena.');
      expect(s.stage, WelcomeStage.nameConfirm);
      expect(s.draft.heardName, 'Meena');
      expect(s.draft.name, isEmpty, reason: 'never silently accepted');
      final confirmed = WelcomeMachine.confirmHeard(s);
      expect(confirmed.draft.name, 'Meena');
      expect(confirmed.draft.heardName, isNull);
      expect(confirmed.stage, WelcomeStage.age);
    });

    test('empty or punctuation-only recognition stays on the name screen', () {
      final s = WelcomeMachine.heard(at(WelcomeStage.name, draft: const WelcomeDraft()), ' .. ');
      expect(s.stage, WelcomeStage.name);
      expect(s.draft.heardName, isNull);
    });

    test('a typed name counts as confirmed and moves on', () {
      final s = WelcomeMachine.typedName(at(WelcomeStage.name, draft: const WelcomeDraft()), '  Lakshmi  ');
      expect(s.draft.name, 'Lakshmi');
      expect(s.stage, WelcomeStage.age);
    });

    test('back steps one screen; the language screen has no back', () {
      expect(WelcomeMachine.back(at(WelcomeStage.voice)).stage, WelcomeStage.age);
      final first = at(WelcomeStage.language);
      expect(first.canGoBack, isFalse);
      expect(identical(WelcomeMachine.back(first), first), isTrue);
    });

    test('only optional preferences can be skipped', () {
      for (final st in WelcomeStage.values) {
        final s = at(st);
        final skipped = WelcomeMachine.skip(s);
        if (kSkippableStages.contains(st)) {
          expect(skipped.stage.index, st.index + 1, reason: '$st skips forward');
        } else {
          expect(identical(skipped, s), isTrue, reason: '$st is not skippable');
        }
      }
    });

    test('skipping keeps the default value', () {
      final s = WelcomeMachine.skip(at(WelcomeStage.speed));
      expect(s.draft.pace, SpeechPace.medium);
      expect(s.draft.voice, 'daughter');
    });

    test('edit from summary returns to summary after the change', () {
      final edit = WelcomeMachine.edit(at(WelcomeStage.summary), WelcomeStage.speed);
      expect(edit.stage, WelcomeStage.speed);
      expect(edit.returnToSummary, isTrue);
      final changed = WelcomeMachine.update(edit, (d) => d.copyWith(pace: SpeechPace.slow));
      final back = WelcomeMachine.next(changed);
      expect(back.stage, WelcomeStage.summary);
      expect(back.draft.pace, SpeechPace.slow);
      expect(back.returnToSummary, isFalse);
    });

    test('editing the name from summary still asks for confirmation, then returns', () {
      final edit = WelcomeMachine.edit(at(WelcomeStage.summary), WelcomeStage.name);
      final heard = WelcomeMachine.heard(edit, 'Kamala');
      expect(heard.stage, WelcomeStage.nameConfirm);
      expect(WelcomeMachine.confirmHeard(heard).stage, WelcomeStage.summary);
    });

    test('back or skip from an edited screen returns to the summary', () {
      final edit = WelcomeMachine.edit(at(WelcomeStage.summary), WelcomeStage.voice);
      expect(WelcomeMachine.back(edit).stage, WelcomeStage.summary);
      expect(WelcomeMachine.skip(edit).stage, WelcomeStage.summary);
    });

    test('edit is refused outside the summary', () {
      final s = at(WelcomeStage.voice);
      expect(identical(WelcomeMachine.edit(s, WelcomeStage.name), s), isTrue);
    });
  });

  group('language separation', () {
    test('app language follows its own choice, not the speaking language', () {
      const d = WelcomeDraft(conversation: AppLanguage.ta, uiLanguage: AppLanguage.en);
      expect(d.resolvedUi, AppLanguage.en);
      expect(d.copyWith(uiSameAsConversation: true).resolvedUi, AppLanguage.ta);
    });

    test('commit writes the two languages to separate stores', () async {
      await WelcomeStore.commit(const WelcomeDraft(
        conversation: AppLanguage.ta,
        uiLanguage: AppLanguage.en,
        name: 'Asha',
        age: 68,
        voice: 'son',
        pace: SpeechPace.slow,
      ));
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getString(ConversationLanguageController.prefKey), 'ta');
      expect(conversationLanguage.value, AppLanguage.ta);
      expect(appLanguage.value, AppLanguage.en);
      expect(prefs.getString('settings_voice'), 'son');
      expect(prefs.getDouble('settings_speech_rate'), closeTo(SpeechPace.slow.rate, 1e-9));
      expect(prefs.getString('user_profile_name'), 'Asha');
      expect(prefs.getInt('user_profile_age'), 68);
      expect(prefs.getBool(kWelcomeDoneKey), isTrue);
      expect(prefs.getString(kWelcomeProgressKey), isNull);
    });

    test('changing the app language later leaves the speaking language alone', () async {
      await conversationLanguage.setLanguage(AppLanguage.ta);
      await appLanguage.setLanguage(AppLanguage.hi);
      expect(conversationLanguage.value, AppLanguage.ta);
      final fresh = ConversationLanguageController();
      await fresh.loadSaved();
      expect(fresh.value, AppLanguage.ta);
    });

    test('an install from before the split keeps speaking its old language', () async {
      SharedPreferences.setMockInitialValues({'saarthi_language': 'kn'});
      final c = ConversationLanguageController();
      await c.loadSaved();
      expect(c.value, AppLanguage.kn);
    });
  });

  group('voice preferences', () {
    test('speech paces are real, distinct rates inside the native range', () {
      final rates = SpeechPace.values.map((p) => p.rate).toList();
      expect(rates, orderedEquals([...rates]..sort()));
      expect(rates.toSet().length, rates.length);
      for (final r in rates) {
        expect(r, inInclusiveRange(SaarthiSettings.minRate, SaarthiSettings.maxRate));
      }
      expect(SpeechPace.medium.rate, const SaarthiSettings().speechRate, reason: 'medium is the existing default');
    });

    test('nearest maps a slider rate to the closest preset', () {
      expect(SpeechPace.nearest(0.62), SpeechPace.slow);
      expect(SpeechPace.nearest(0.86), SpeechPace.medium);
      expect(SpeechPace.nearest(1.2), SpeechPace.fast);
    });

    test('applyVoice saves voice and rate at once', () async {
      await WelcomeStore.applyVoice(voice: 'son', pace: SpeechPace.fast);
      expect(SettingsStore.current.value.voice, 'son');
      expect(SettingsStore.current.value.speechRate, SpeechPace.fast.rate);
      final loaded = await SettingsStore.load();
      expect(loaded.voice, 'son');
      expect(loaded.clampedRate, closeTo(SpeechPace.fast.rate, 1e-9));
    });

    test('an unknown voice in saved progress falls back to the default voice', () {
      final d = WelcomeDraft.fromJson({'voice': 'robot', 'pace': 'warp'});
      expect(d.voice, SaarthiSettings.defaultVoice);
      expect(d.pace, SpeechPace.medium);
    });
  });

  group('interrupted sessions', () {
    test('progress round-trips through storage', () async {
      const s = WelcomeState(
        stage: WelcomeStage.speed,
        draft: WelcomeDraft(conversation: AppLanguage.te, name: 'Ravi', age: 70, voice: 'son', pace: SpeechPace.slow),
      );
      await WelcomeStore.saveProgress(s);
      final back = await WelcomeStore.loadProgress();
      expect(back!.stage, WelcomeStage.speed);
      expect(back.draft.conversation, AppLanguage.te);
      expect(back.draft.name, 'Ravi');
      expect(back.draft.age, 70);
      expect(back.draft.voice, 'son');
      expect(back.draft.pace, SpeechPace.slow);
    });

    test('a run stopped on the confirmation screen restarts at the name question', () {
      final s = WelcomeState.fromJson({
        'stage': 'nameConfirm',
        'draft': {'conversation': 'ta'},
      });
      expect(s.stage, WelcomeStage.name);
      expect(s.draft.heardName, isNull, reason: 'an unconfirmed transcription is not restored');
    });

    test('a later stage without a confirmed name falls back to the name question', () {
      final s = WelcomeState.fromJson({
        'stage': 'voice',
        'draft': {'name': ''},
      });
      expect(s.stage, WelcomeStage.name);
    });

    test('corrupt saved progress is ignored', () async {
      SharedPreferences.setMockInitialValues({kWelcomeProgressKey: '{not json'});
      expect(await WelcomeStore.loadProgress(), isNull);
      SharedPreferences.setMockInitialValues({kWelcomeProgressKey: jsonEncode([1, 2])});
      expect(await WelcomeStore.loadProgress(), isNull);
    });

    test('an out-of-range saved age is dropped', () {
      expect(WelcomeDraft.fromJson({'age': 400}).age, isNull);
    });
  });

  group('cleanName', () {
    test('strips lead-ins, punctuation and extra spaces', () {
      expect(cleanName("I'm  Meena Kumari!"), 'Meena Kumari');
      expect(cleanName('call me Appa.'), 'Appa');
      expect(cleanName('சாரதா।'), 'சாரதா');
      expect(cleanName('Dakshin Call me Dakshin'), 'Dakshin');
      expect(cleanName('Dakshin. Call me Dakshin.'), 'Dakshin');
      expect(cleanName('My name is Dakshin, you can call me Dakshin'), 'Dakshin');
      expect(cleanName('Hi Saarthi, my name is Meena Kumari!'), 'Meena Kumari');
      expect(cleanName('Call me Dakshin please'), 'Dakshin');
      expect(cleanName('Dakshin Dakshin'), 'Dakshin');
      expect(cleanName('Dakshin Raj Dakshin Raj'), 'Dakshin Raj');
    });

    test('caps the length', () {
      expect(cleanName('a' * 60).length, kMaxNameLength);
    });
  });

  group('parseSpokenAge', () {
    test('parses bare digits, sentences, self-corrections, and Indic digits', () {
      expect(parseSpokenAge('68'), 68);
      expect(parseSpokenAge('I am 72 years old'), 72);
      expect(parseSpokenAge('65 no 68'), 68);
      expect(parseSpokenAge('मेरी उम्र ७० साल है'), 70);
      expect(parseSpokenAge('என் வயது ௬௫'), 65);
    });

    test('parses English number words', () {
      expect(parseSpokenAge('twenty one'), 21);
      expect(parseSpokenAge('I am sixty-eight years old'), 68);
      expect(parseSpokenAge('one hundred and five'), 105);
      expect(parseSpokenAge('eighteen'), 18);
    });

    test('rejects out-of-range and non-age utterances', () {
      expect(parseSpokenAge('250'), isNull);
      expect(parseSpokenAge('0'), isNull);
      expect(parseSpokenAge('hello'), isNull);
    });
  });

  test('UserProfile age is optional', () async {
    await UserProfileStore.save(const UserProfile(name: 'Asha'));
    expect((await UserProfileStore.load()).age, isNull);
  });
}
