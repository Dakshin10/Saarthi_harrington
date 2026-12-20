import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:saarthi/companion/companion_bridge.dart';
import 'package:saarthi/companion/family/family_link_api.dart';
import 'package:saarthi/companion/family/family_pair_screen.dart';
import 'package:saarthi/companion/med/medicines_screen.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/app_theme.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/core/conversation_language.dart';
import 'package:saarthi/core/design_tokens.dart';
import 'package:saarthi/core/settings_store.dart';
import 'package:saarthi/core/user_profile.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/destination_icons.dart';
import 'package:saarthi/features/main/home_conversation.dart';
import 'package:saarthi/features/main/home_scenery.dart';
import 'package:saarthi/features/main/main_header_widgets.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/main/voice_interaction_view.dart';
import 'package:saarthi/features/main/main_talk_widgets.dart';
import 'package:saarthi/main.dart';

import 'support/type_box.dart';

Color familyIconColor(WidgetTester tester) =>
    tester.widget<DestinationIcon>(find.byKey(const Key('main_family_icon'))).color;

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const hostChannel = MethodChannel('ai.saarthi/host');
  late List<MethodCall> hostCalls;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    conversationLanguage.value = AppLanguage.en;
    SettingsStore.current.value = const SaarthiSettings();
    UserProfileStore.current.value = const UserProfile();
    ConversationController.shared.reset();
    CompanionBridge.familyConnected.value = false;
    hostCalls = [];

    final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(hostChannel, (call) async {
      hostCalls.add(call);
      if (call.method == 'getTaskOutcomes') return <dynamic>[];
      if (call.method == 'getPermissionsStatus') {
        return <String, dynamic>{'accessibility': true, 'overlay': true};
      }
      if (call.method == 'handleVoiceCommand') return false;
      return true;
    });
    messenger.setMockMethodCallHandler(CompanionBridge.channel, (call) async {
      if (call.method == 'med.list') return {'reminders': [], 'doses': []};
      if (call.method == 'getConsents') return {'share_with_family': false};
      if (call.method == 'getLine') return 'Your family sent a lesson.';
      return null;
    });
  });

  tearDown(() {
    final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(hostChannel, null);
    messenger.setMockMethodCallHandler(CompanionBridge.channel, null);
  });

  SaarthiBackendApi mockApi({List<String>? seenPrompts}) {
    final client = MockClient((request) async {
      if (request.url.path.endsWith('/v1/health/live')) {
        return http.Response(jsonEncode({'status': 'ok'}), 200);
      }
      if (request.url.path.endsWith('/v1/health/ready')) {
        return http.Response(
          jsonEncode({'status': 'ok', 'degraded': false, 'checks': {'db': 'ok', 'llm': 'ok'}}),
          200,
        );
      }
      if (request.url.path.endsWith('/devices/register')) {
        return http.Response(jsonEncode({'device_token': 'tok'}), 201);
      }
      if (request.url.path.endsWith('/v1/sessions')) {
        return http.Response(jsonEncode({'session_id': 'sess'}), 201);
      }
      if (request.url.path.endsWith('/events')) {
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        final utt = body['utterance'];
        final text = utt is Map ? (utt['text'] ?? '').toString() : (utt ?? '').toString();
        seenPrompts?.add(text);
        return http.Response(
          jsonEncode({
            'app_package': 'com.android.settings',
            'directive': {'caption_text': 'Ready', 'speech_text': 'Ready'},
            'high_level_plan': ['Open Settings', 'Tap Display'],
          }),
          200,
        );
      }
      return http.Response('{}', 200);
    });
    return SaarthiBackendApi(client: client, isEmulatorOverride: false);
  }

  testWidgets('Main screen shows mic, type box, Medicines and Family cards; no chips or bottom nav',
      (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: const MainScreen(accessibilityEnabled: true, familyPolling: false),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('primary_action')), findsOneWidget);
    expect(find.text('Talk to Saarthi'), findsOneWidget);
    expect(find.byKey(const Key('main_type_field')), findsOneWidget);
    expect(find.byKey(const Key('main_suggestion_chips')), findsNothing);
    expect(find.byKey(const Key('main_medicines_card')), findsOneWidget);
    expect(find.byKey(const Key('main_family_card')), findsOneWidget);
    expect(find.byKey(const Key('main_settings_btn')), findsOneWidget);

    expect(find.byType(NavigationBar), findsNothing);
    expect(find.text('Message Chat'), findsNothing);
    expect(find.text('Learn something'), findsNothing);
  });

  testWidgets('Language chip opens picker grid and switches language on Main screen', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: const MainScreen(accessibilityEnabled: true, familyPolling: false),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('home_language_chip')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('language_picker_grid')), findsOneWidget);

    await tester.tap(find.text('தமிழ்'));
    await tester.pumpAndSettle();
    expect(appLanguage.value, AppLanguage.ta);
    expect(find.text('சாரதியிடம் பேசுங்கள்'), findsOneWidget);
  });

  testWidgets('A typed request opens the conversation page, and home is back after the guide starts',
      (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: const MainScreen(accessibilityEnabled: true, familyPolling: false),
      ),
    );
    await tester.pumpAndSettle();

    await openMainTypeField(tester);
    await tester.enterText(find.byKey(const Key('main_type_field')), 'WhatsApp font size');
    await tester.tap(find.byKey(const Key('main_send_btn')));
    await tester.pump();
    expect(find.byType(HomeConversation), findsOneWidget);
    expect(find.byType(VoiceInteractionView), findsOneWidget, reason: 'the request opens the conversation page');
    expect(tester.state<NavigatorState>(find.byType(Navigator)).canPop(), isFalse);
    await tester.pumpAndSettle();

    expect(hostCalls.where((c) => c.method == 'startGuidance'), hasLength(1));
    expect(find.byType(HomeConversation), findsNothing);
    expect(find.byType(MainScreen), findsOneWidget);
    expect(find.text('WhatsApp font size'), findsNothing);
    expect(find.text('Start Guidance'), findsNothing);
  });

  testWidgets('Medicines and Family each have exactly one UI entry; Settings has neither',
      (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: const MainScreen(accessibilityEnabled: true, familyPolling: false),
      ),
    );
    await tester.pumpAndSettle();

    // Medicines card opens MedicinesScreen.
    await tester.ensureVisible(find.byKey(const Key('main_medicines_card')));
    await tester.tap(find.byKey(const Key('main_medicines_card')));
    await tester.pumpAndSettle();
    expect(find.byType(MedicinesScreen), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();

    // Family card opens FamilyPairScreen.
    await tester.ensureVisible(find.byKey(const Key('main_family_card')));
    await tester.tap(find.byKey(const Key('main_family_card')));
    await tester.pumpAndSettle();
    expect(find.byType(FamilyPairScreen), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();

    // Settings has neither Medicines nor Connect family tile.
    await tester.ensureVisible(find.byKey(const Key('main_settings_btn')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('main_settings_btn')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('family_connect_tile')), findsNothing);
    expect(find.byKey(const Key('med_section')), findsNothing);
    expect(find.byKey(const Key('add_local_med_btn')), findsNothing);

    final list = find.descendant(of: find.byKey(const Key('settings_list')), matching: find.byType(Scrollable)).first;
    await tester.scrollUntilVisible(find.byKey(const Key('settings_more_for_family')), 150, scrollable: list);
    await tester.ensureVisible(find.byKey(const Key('settings_more_for_family')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('settings_more_for_family')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('family_connect_tile')), findsNothing);
    expect(find.byKey(const Key('med_section')), findsNothing);
    expect(find.byKey(const Key('add_local_med_btn')), findsNothing);
  });

  testWidgets('Family lesson invite opens the main screen with the lesson request', (tester) async {
    final seen = <String>[];
    final api = mockApi(seenPrompts: seen);

    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          backendApi: api,
          connectivityChecker: () async => true,
        ),
      ),
    );
    await tester.pumpAndSettle();
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);

    final state = tester.state<MainScreenState>(find.byType(MainScreen));
    final future = state.handleFamilyTaskOffer(
      const FamilyTaskOffer(taskId: 'ft_1', skillId: 'sys.font_size', caregiverName: 'Kavya'),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('family_task_invite')), findsOneWidget);
    await tester.tap(find.byKey(const Key('family_task_yes')));
    await tester.pumpAndSettle();
    await future;

    expect(seen, contains('Make my phone text bigger'));
    expect(hostCalls.where((c) => c.method == 'startGuidance'), hasLength(1));
  });

  testWidgets('/chat route alias opens MainScreen with passed argument', (tester) async {
    SharedPreferences.setMockInitialValues({'onboarding_done_v1': true});
    await tester.pumpWidget(const SaarthiApp());
    await tester.pump(const Duration(milliseconds: 200));

    final nav = tester.state<NavigatorState>(find.byType(Navigator));
    nav.pushNamed('/chat', arguments: 'WhatsApp font size');
    await tester.pumpAndSettle();

    expect(find.byType(MainScreen), findsWidgets);
    expect(hostCalls.where((c) => c.method == 'startGuidance'), hasLength(1));
  });

  testWidgets('Top greeting includes user name when saved',
      (tester) async {
    UserProfileStore.current.value = const UserProfile(name: 'Lakshmi', age: 72);
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          now: () => DateTime(2026, 1, 1, 9),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('main_greeting')), findsOneWidget);
    expect(find.text('Good morning, Lakshmi!'), findsOneWidget);

    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          now: () => DateTime(2026, 1, 1, 19),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Good evening, Lakshmi!'), findsOneWidget);

    UserProfileStore.current.value = const UserProfile();
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          now: () => DateTime(2026, 1, 1, 9),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Good morning!'), findsOneWidget);
  });

  for (final hasActionMode in [false, true]) {
    testWidgets('groups are evenly spaced on a tall phone (action mode: $hasActionMode)', (tester) async {
      tester.view.physicalSize = const Size(390, 1200);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);
      addTearDown(ActionMode.reset);
      await tester.pumpWidget(
        MaterialApp(
          theme: SaarthiTheme.light,
          home: const MainScreen(accessibilityEnabled: true, familyPolling: false),
        ),
      );
      ActionMode.available.value = hasActionMode;
      await tester.pumpAndSettle();

      final groups = [
        find.byType(MainTopBar),
        find.byKey(const Key('main_status_row')),
        find.byKey(const Key('main_greeting')),
        find.byKey(const Key('primary_action')),
        find.byType(MainTypeBox),
        if (hasActionMode) find.byKey(const Key('action_mode_toggle')),
        find.byType(MainDestinationCards),
        find.byType(LandscapeFooter),
      ].map(tester.getRect).toList();
      final gaps = [for (var i = 1; i < groups.length; i++) groups[i].top - groups[i - 1].bottom];
      for (final gap in gaps) {
        expect(gap, moreOrLessEquals(gaps.first, epsilon: 0.5), reason: '$gaps');
      }
      expect(gaps.first, greaterThanOrEqualTo(SaarthiSpace.md));
      expect(groups.last.bottom, moreOrLessEquals(1200));
      expect(groups[3].center.dx, moreOrLessEquals(195, epsilon: 0.5));
    });
  }

  testWidgets('Family button shows red when disconnected and green when connected to website',
      (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: const MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          familyConnected: false,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(familyIconColor(tester), kFamilyDisconnectedLight);
    expect(find.bySemanticsLabel('Family, Not connected'), findsOneWidget);

    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: const MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
          familyConnected: true,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(familyIconColor(tester), SaarthiPalette.light.success);
    expect(find.bySemanticsLabel('Family, Connected'), findsOneWidget);
  });

  testWidgets('Family button reacts live to CompanionBridge.familyConnected changes', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: SaarthiTheme.light,
        home: const MainScreen(
          accessibilityEnabled: true,
          familyPolling: false,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(
      familyIconColor(tester),
      kFamilyDisconnectedLight,
    );

    CompanionBridge.familyConnected.value = true;
    await tester.pump();
    expect(
      familyIconColor(tester),
      SaarthiPalette.light.success,
    );

    CompanionBridge.familyConnected.value = false;
    await tester.pump();
    expect(
      familyIconColor(tester),
      kFamilyDisconnectedLight,
    );
  });
}
