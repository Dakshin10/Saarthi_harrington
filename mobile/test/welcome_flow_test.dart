import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/conversation_language.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/core/user_profile.dart';
import 'package:saarthi/features/onboarding/welcome/intro_splash.dart';
import 'package:saarthi/features/onboarding/welcome/welcome_copy.dart';
import 'package:saarthi/features/onboarding/welcome/welcome_flow.dart';
import 'package:saarthi/features/onboarding/welcome/welcome_machine.dart';
import 'package:saarthi/features/onboarding/welcome/welcome_voice.dart';

/// Records what Saarthi says and hands back a scripted answer for the mic.
class FakeVoice implements WelcomeVoice {
  final said = <(String, AppLanguage)>[];
  final heardQueue = <HeardName>[];
  int listens = 0;
  int stops = 0;
  int speechStops = 0;
  bool speakingNow = false;
  bool overlapped = false;

  /// When set, say() waits for it, so a test can hold Saarthi mid-sentence.
  Completer<void>? holdSpeech;

  @override
  Future<void> say(String text, AppLanguage lang) async {
    said.add((text, lang));
    speakingNow = true;
    final hold = holdSpeech;
    if (hold != null) await hold.future;
    speakingNow = false;
  }

  @override
  Future<void> stopSpeaking() async {
    speechStops++;
    speakingNow = false;
    final hold = holdSpeech;
    if (hold != null && !hold.isCompleted) hold.complete();
  }

  @override
  Future<HeardName> listenForName(AppLanguage lang) async {
    if (speakingNow) overlapped = true;
    listens++;
    return heardQueue.isEmpty ? const HeardName(HeardKind.nothing) : heardQueue.removeAt(0);
  }

  @override
  Future<void> stopListening() async => stops++;
}

Widget host(Widget child) => MaterialApp(
      // The bloom loops while idle; with animations off it is drawn still, so pumpAndSettle works.
      builder: (context, c) => MediaQuery(data: MediaQuery.of(context).copyWith(disableAnimations: true), child: c!),
      home: child,
    );

Future<void> tapKey(WidgetTester tester, String key) async {
  final f = find.byKey(Key(key));
  await tester.ensureVisible(f);
  await tester.pumpAndSettle();
  await tester.tap(f);
  await tester.pumpAndSettle();
}

void main() {
  setUp(() {
    // The phone side answers every bridge call at once (settings are applied, nothing else).
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(const MethodChannel('ai.saarthi/host'), (call) async => null);
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    conversationLanguage.value = AppLanguage.en;
    SettingsStore.current.value = const SaarthiSettings();
    UserProfileStore.current.value = const UserProfile();
  });

  Future<void> bigScreen(WidgetTester tester) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.5;
    addTearDown(tester.view.reset);
  }

  testWidgets('full journey: Tamil speech, English screens, male voice, slow speed', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()..heardQueue.add(const HeardName(HeardKind.text, 'என் பெயர் மீனா'));
    var finished = false;
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () => finished = true)));
    await tester.pumpAndSettle();

    // 1. Speaking language: nothing is spoken before a language is chosen.
    expect(find.text(WelcomeCopy.languageTitle.en), findsOneWidget);
    expect(voice.said, isEmpty);
    await tester.tap(find.text('தமிழ்'));
    await tester.pumpAndSettle();
    expect(conversationLanguage.value, AppLanguage.ta);
    expect(appLanguage.value, AppLanguage.en, reason: 'speaking language must not change the app language');
    await tapKey(tester, 'welcome_continue');

    // 2-3. Saarthi greets in Tamil and asks the name.
    expect(voice.said.last, (WelcomeCopy.greeting.ta, AppLanguage.ta));
    expect(find.text(WelcomeCopy.greeting.ta), findsOneWidget);
    await tapKey(tester, 'welcome_mic');
    expect(voice.listens, 1);
    expect(voice.overlapped, isFalse, reason: 'the mic never opens while Saarthi speaks');

    // Confirmation shows the cleaned name and does not accept it on its own.
    expect(find.byKey(const Key('welcome_heard_name')), findsOneWidget);
    expect(find.text('என் பெயர் மீனா'), findsOneWidget, reason: 'Tamil lead-in is kept: only confirmed text is used');
    expect(UserProfileStore.current.value.name, isNull);
    await tapKey(tester, 'welcome_name_yes');

    // Age: skipped.
    expect(find.text(WelcomeCopy.ageQuestion.ta), findsOneWidget);
    await tapKey(tester, 'welcome_skip');

    // 4. Voice: picking male saves it and plays a preview.
    await tapKey(tester, 'welcome_voice_son');
    expect(SettingsStore.current.value.voice, 'son');
    expect(voice.said.last.$1, WelcomeCopy.voiceSample.ta);
    await tapKey(tester, 'welcome_continue');

    // 5. Speed: slow changes the real speech rate and plays a sample.
    await tapKey(tester, 'welcome_pace_slow');
    expect(SettingsStore.current.value.speechRate, SpeechPace.slow.rate);
    expect(voice.said.last.$1, WelcomeCopy.speedSample.ta);
    await tapKey(tester, 'welcome_continue');

    // 6. App language: English, while speech stays Tamil.
    expect(find.text(WelcomeCopy.uiQuestion.ta), findsOneWidget);
    await tapKey(tester, 'welcome_ui_en');
    await tapKey(tester, 'welcome_continue');

    // 7. Summary in English (the app language), spoken in Tamil.
    expect(find.byKey(const Key('welcome_summary_card')), findsOneWidget);
    expect(find.text(WelcomeCopy.rowSpeaking.en), findsOneWidget);
    expect(find.text('தமிழ்'), findsOneWidget);
    expect(find.text('English'), findsOneWidget);
    expect(find.text(WelcomeCopy.male.en), findsOneWidget);
    expect(find.text(WelcomeCopy.slow.en), findsOneWidget);
    expect(voice.said.last, (WelcomeCopy.summarySpoken.ta, AppLanguage.ta));

    await tapKey(tester, 'welcome_continue');
    expect(finished, isTrue);
    expect(conversationLanguage.value, AppLanguage.ta);
    expect(appLanguage.value, AppLanguage.en);
    expect(UserProfileStore.current.value.name, 'என் பெயர் மீனா');
    expect(UserProfileStore.current.value.age, isNull);
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool(kWelcomeDoneKey), isTrue);
    expect(prefs.getBool('onboarding.voice_test_ok'), isTrue, reason: 'a played preview ticks the family voice check');
    expect(voice.overlapped, isFalse);
  });

  testWidgets('mic refused: Saarthi offers typing, and a typed name is used', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()..heardQueue.add(const HeardName(HeardKind.micDenied));
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();
    await tapKey(tester, 'welcome_continue');
    await tapKey(tester, 'welcome_mic');

    expect(find.text(WelcomeCopy.micDenied.en), findsOneWidget);
    expect(find.byKey(const Key('welcome_name_field')), findsOneWidget);
    await tester.enterText(find.byKey(const Key('welcome_name_field')), 'Asha');
    await tapKey(tester, 'welcome_save_name');
    expect(find.text(WelcomeCopy.ageQuestion.en), findsOneWidget, reason: 'typed names need no extra confirmation');
  });

  testWidgets('nothing heard: asks to try again and stays on the name screen', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice();
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();
    await tapKey(tester, 'welcome_continue');
    await tapKey(tester, 'welcome_mic');
    expect(find.byKey(const Key('welcome_name_error')), findsOneWidget);
    expect(find.byKey(const Key('welcome_mic')), findsOneWidget);
    expect(find.byKey(const Key('welcome_type_name')), findsOneWidget, reason: 'typing is always offered');
  });

  testWidgets('"Edit my name" opens the field with the heard name to correct', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()..heardQueue.add(const HeardName(HeardKind.text, 'Mina'));
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();
    await tapKey(tester, 'welcome_continue');
    await tapKey(tester, 'welcome_mic');
    await tapKey(tester, 'welcome_name_edit');
    final field = tester.widget<TextField>(find.byKey(const Key('welcome_name_field')));
    expect(field.controller!.text, 'Mina');
    await tester.enterText(find.byKey(const Key('welcome_name_field')), 'Meena');
    await tapKey(tester, 'welcome_save_name');
    expect(find.text(WelcomeCopy.ageQuestion.en), findsOneWidget);
  });

  testWidgets('mic stays closed while Saarthi is speaking', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()..holdSpeech = Completer<void>();
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();
    await tapKey(tester, 'welcome_continue'); // greeting starts and is held
    await tester.tap(find.byKey(const Key('welcome_mic')), warnIfMissed: false);
    await tester.pump();
    expect(voice.listens, 0);
    voice.holdSpeech!.complete();
    voice.holdSpeech = null;
    await tester.pumpAndSettle();
    await tapKey(tester, 'welcome_mic');
    expect(voice.listens, 1);
  });

  testWidgets('back button walks back; edit from the summary returns to it', (tester) async {
    await bigScreen(tester);
    SharedPreferences.setMockInitialValues({
      kWelcomeProgressKey:
          '{"stage":"summary","draft":{"conversation":"en","ui":"en","uiSame":false,"name":"Asha","age":70,"voice":"daughter","pace":"medium"}}',
    });
    final voice = FakeVoice();
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('welcome_summary_card')), findsOneWidget, reason: 'resumed where it stopped');

    await tapKey(tester, 'welcome_edit_speed');
    expect(find.text(WelcomeCopy.speedQuestion.en), findsOneWidget);
    await tapKey(tester, 'welcome_pace_fast');
    await tapKey(tester, 'welcome_continue');
    expect(find.byKey(const Key('welcome_summary_card')), findsOneWidget);
    expect(find.text(WelcomeCopy.fast.en), findsOneWidget);

    await tapKey(tester, 'welcome_back');
    expect(find.text(WelcomeCopy.uiQuestion.en), findsOneWidget);
  });

  testWidgets('progress is saved after each step (an interrupted run can resume)', (tester) async {
    await bigScreen(tester);
    await tester.pumpWidget(host(WelcomeFlow(voice: FakeVoice(), onFinished: () {})));
    await tester.pumpAndSettle();
    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    await tapKey(tester, 'welcome_continue');
    final saved = await WelcomeStore.loadProgress();
    expect(saved!.stage, WelcomeStage.name);
    expect(saved.draft.conversation, AppLanguage.hi);
  });

  testWidgets('leaving the app while listening closes the mic', (tester) async {
    await bigScreen(tester);
    final listening = Completer<HeardName>();
    final voice = _SlowEarVoice(listening.future);
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();
    await tapKey(tester, 'welcome_continue');
    await tester.tap(find.byKey(const Key('welcome_mic')));
    await tester.pump();
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    await tester.pump();
    expect(voice.stops, greaterThanOrEqualTo(1));
    // A late answer from the closed mic is ignored.
    listening.complete(const HeardName(HeardKind.text, 'Late'));
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('welcome_heard_name')), findsNothing);
  });

  testWidgets('splash moves on by itself', (tester) async {
    var done = 0;
    await tester.pumpWidget(MaterialApp(home: IntroSplash(onDone: () => done++)));
    await tester.pump(const Duration(milliseconds: 500));
    expect(done, 0);
    await tester.pump(IntroSplash.duration);
    await tester.pump();
    expect(done, 1);
    expect(find.text('Saarthi'), findsOneWidget);
  });

  testWidgets('"Say it again" opens mic immediately without repeating greeting and advances on speech end', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()
      ..heardQueue.addAll([
        const HeardName(HeardKind.text, 'Wrong'),
        const HeardName(HeardKind.text, 'Dakshin'),
      ]);
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();

    await tapKey(tester, 'welcome_continue');
    expect(voice.said.where((e) => e.$1 == WelcomeCopy.greeting.en).length, 1);

    await tapKey(tester, 'welcome_mic');
    expect(voice.listens, 1);
    expect(find.text('Wrong'), findsOneWidget);

    await tapKey(tester, 'welcome_name_again');
    expect(
      voice.said.where((e) => e.$1 == WelcomeCopy.greeting.en).length,
      1,
      reason: 'Say it again must not repeat the greeting',
    );
    expect(voice.listens, 2, reason: 'Say it again must open the mic directly');
    expect(find.text('Dakshin'), findsOneWidget);
    expect(find.byKey(const Key('welcome_name_yes')), findsOneWidget);
  });

  testWidgets('"Say it again" while confirmation speaks stops TTS and opens mic without overlap', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()..heardQueue.add(const HeardName(HeardKind.text, 'First'));
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();

    await tapKey(tester, 'welcome_continue');
    voice.holdSpeech = Completer<void>();
    await tester.tap(find.byKey(const Key('welcome_mic')));
    await tester.pump();

    // Hold is now active for confirmQuestion; tap Say it again mid-speech.
    voice.heardQueue.add(const HeardName(HeardKind.text, 'Second'));
    await tester.tap(find.byKey(const Key('welcome_name_again')));
    await tester.pumpAndSettle();

    expect(voice.speechStops, greaterThanOrEqualTo(1));
    expect(voice.overlapped, isFalse);
    expect(voice.said.where((e) => e.$1 == WelcomeCopy.greeting.en).length, 1);
    expect(voice.listens, 2);
    expect(find.text('Second'), findsOneWidget);
  });

  testWidgets('"Edit my name" does not repeat the greeting', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()..heardQueue.add(const HeardName(HeardKind.text, 'Mina'));
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();

    await tapKey(tester, 'welcome_continue');
    await tapKey(tester, 'welcome_mic');
    await tapKey(tester, 'welcome_name_edit');

    expect(voice.said.where((e) => e.$1 == WelcomeCopy.greeting.en).length, 1);
    expect(find.byKey(const Key('welcome_name_field')), findsOneWidget);
  });

  testWidgets('age voice input fills the age field and persists on continue', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()
      ..heardQueue.addAll([
        const HeardName(HeardKind.text, 'Dakshin'),
        const HeardName(HeardKind.text, 'I am sixty-eight years old'),
      ]);
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();

    await tapKey(tester, 'welcome_continue');
    await tapKey(tester, 'welcome_mic');
    await tapKey(tester, 'welcome_name_yes');
    expect(find.text(WelcomeCopy.ageQuestion.en), findsOneWidget);

    await tapKey(tester, 'welcome_age_mic');
    final field = tester.widget<TextField>(find.byKey(const Key('welcome_age_field')));
    expect(field.controller!.text, '68');

    await tapKey(tester, 'welcome_continue');
    expect(find.text(WelcomeCopy.voiceQuestion.en), findsOneWidget);
    final saved = await WelcomeStore.loadProgress();
    expect(saved!.draft.age, 68);
  });

  testWidgets('unrecognized age voice input shows error and keeps field usable', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()
      ..heardQueue.addAll([
        const HeardName(HeardKind.text, 'Dakshin'),
        const HeardName(HeardKind.text, 'hello'),
      ]);
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();

    await tapKey(tester, 'welcome_continue');
    await tapKey(tester, 'welcome_mic');
    await tapKey(tester, 'welcome_name_yes');
    await tapKey(tester, 'welcome_age_mic');

    expect(find.byKey(const Key('welcome_age_voice_error')), findsOneWidget);
    expect(find.text(WelcomeCopy.ageNotHeard.en), findsOneWidget);
    await tester.enterText(find.byKey(const Key('welcome_age_field')), '70');
    await tapKey(tester, 'welcome_continue');
    expect(find.text(WelcomeCopy.voiceQuestion.en), findsOneWidget);
  });

  testWidgets('mic denied on age step shows message without crashing', (tester) async {
    await bigScreen(tester);
    final voice = FakeVoice()
      ..heardQueue.addAll([
        const HeardName(HeardKind.text, 'Dakshin'),
        const HeardName(HeardKind.micDenied),
      ]);
    await tester.pumpWidget(host(WelcomeFlow(voice: voice, onFinished: () {})));
    await tester.pumpAndSettle();

    await tapKey(tester, 'welcome_continue');
    await tapKey(tester, 'welcome_mic');
    await tapKey(tester, 'welcome_name_yes');
    await tapKey(tester, 'welcome_age_mic');

    expect(find.byKey(const Key('welcome_age_voice_error')), findsOneWidget);
    expect(find.text(WelcomeCopy.micDeniedAge.en), findsOneWidget);
    expect(find.byKey(const Key('welcome_age_field')), findsOneWidget);
  });
}

class _SlowEarVoice extends FakeVoice {
  _SlowEarVoice(this.answer);
  final Future<HeardName> answer;

  @override
  Future<HeardName> listenForName(AppLanguage lang) {
    listens++;
    return answer;
  }
}
