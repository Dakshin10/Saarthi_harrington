import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:saarthi/companion/companion_bridge.dart';
import 'package:saarthi/companion/family/family_pair_screen.dart';
import 'package:saarthi/companion/med/medicines_screen.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/app_theme.dart';
import 'package:saarthi/core/backend_api.dart';
import 'package:saarthi/core/conversation_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/conversation/voice_screen_router.dart';
import 'package:saarthi/features/main/main_screen.dart';
import 'package:saarthi/features/preferences/preferences_screen.dart';

import 'support/type_box.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const hostChannel = MethodChannel('ai.saarthi/host');
  late List<String> backendUtterances;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    conversationLanguage.value = AppLanguage.en;
    ConversationController.shared.reset();
    backendUtterances = [];

    final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(hostChannel, (call) async {
      if (call.method == 'getTaskOutcomes') return <dynamic>[];
      if (call.method == 'getPermissionsStatus') {
        return <String, dynamic>{'accessibility': true, 'overlay': true};
      }
      if (call.method == 'handleVoiceCommand') return false;
      return true;
    });
    messenger.setMockMethodCallHandler(CompanionBridge.channel, (call) async {
      if (call.method == 'med.list') return {'reminders': [], 'doses': []};
      if (call.method == 'med.route') return {'kind': 'none'};
      if (call.method == 'getConsents') return {'share_with_family': false};
      return null;
    });
  });

  tearDown(() {
    final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(hostChannel, null);
    messenger.setMockMethodCallHandler(CompanionBridge.channel, null);
  });

  SaarthiBackendApi countingApi() {
    final client = MockClient((request) async {
      if (request.url.path.endsWith('/devices/register')) {
        return http.Response(jsonEncode({'device_token': 'tok'}), 201);
      }
      if (request.url.path.endsWith('/v1/sessions')) {
        return http.Response(jsonEncode({'session_id': 'sess'}), 201);
      }
      if (request.url.path.endsWith('/events')) {
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        backendUtterances.add((body['utterance'] as Map<String, dynamic>)['text'].toString());
        return http.Response(
          jsonEncode({
            'directive': {'caption_text': 'Ok', 'speech_text': 'Ok'},
          }),
          200,
        );
      }
      return http.Response('{}', 200);
    });
    return SaarthiBackendApi(client: client, isEmulatorOverride: false);
  }

  group('matchVoiceScreenTarget (6 languages)', () {
    test('matches Medicines in all 6 languages', () {
      for (final phrase in [
        'add medicine',
        'show my medicines',
        'மருந்து சேர்',
        'மருந்து காட்டு',
        'दवा जोड़ो',
        'दवाई दिखाओ',
        'ಔಷಧಿ ಸೇರಿಸು',
        'ಮನೆ ಔಷಧಿ ತೋರಿಸು'.replaceFirst('ಮನೆ ', ''),
        'మందు చేర్చు',
        'മരുന്ന് ചേർക്കുക',
      ]) {
        expect(matchVoiceScreenTarget(phrase), VoiceScreenTarget.medicines, reason: phrase);
      }
    });

    test('matches Family in all 6 languages', () {
      for (final phrase in [
        'connect family',
        'connect my son',
        'connect daughter',
        'குடும்பத்தை இணை',
        'परिवार जोड़ो',
        'ಕುಟುಂಬವನ್ನು ಜೋಡಿಸು',
        'కుటుంబాన్ని జత చేయి',
        'കുടുംബത്തെ ബന്ധിപ്പിക്കൂ',
      ]) {
        expect(matchVoiceScreenTarget(phrase), VoiceScreenTarget.family, reason: phrase);
      }
    });

    test('matches Settings in all 6 languages and ignores external app settings', () {
      for (final phrase in [
        'open settings',
        'change language',
        'speak slower',
        'அமைப்புகள்',
        'மொழி மாற்று',
        'सेटिंग्स',
        'धीरे बोलो',
        'ಸೆಟ್ಟಿಂಗ್ಸ್',
        'సెట్టింగ్స్',
        'സെറ്റിംഗ്സ്',
      ]) {
        expect(matchVoiceScreenTarget(phrase), VoiceScreenTarget.settings, reason: phrase);
      }

      expect(matchVoiceScreenTarget('Open WhatsApp settings'), isNull);
      expect(matchVoiceScreenTarget('Open phone settings'), isNull);
      expect(matchVoiceScreenTarget('How do I make a video call?'), isNull);
      expect(matchVoiceScreenTarget('call my son'), isNull);
    });
  });

  group('"settings" means the phone unless Saarthi is clearly meant', () {
    const own = {
      'en': [
        'settings', 'Open settings', 'Show me the settings, please.', 'Saarthi settings', 'Open Saarthi settings',
        "Open Saarthi's notification settings", 'Saarthi app settings', 'Open the settings of Saarthi',
        'Saarthi, open settings', "Change Saarthi's language", 'Speak slower', 'Change language to Hindi',
      ],
      'ta': ['அமைப்புகள்', 'அமைப்புகளைத் திற', 'செட்டிங்ஸ் காட்டு', 'சாரதியின் அமைப்புகளைத் திற', 'சாரதி அமைப்புகள்', 'மொழியை மாற்று'],
      'hi': ['सेटिंग्स', 'सेटिंग्स खोलो', 'सेटिंग दिखाओ', 'सारथी की सेटिंग्स खोलो', 'सारथी, सेटिंग्स खोलो', 'भाषा बदलो'],
      'kn': ['ಸೆಟ್ಟಿಂಗ್ಸ್', 'ಸೆಟ್ಟಿಂಗ್ಸ್ ತೆರೆಯಿರಿ', 'ಸೆಟ್ಟಿಂಗ್ಸ್ ತೋರಿಸಿ', 'ಸಾರಥಿಯ ಸೆಟ್ಟಿಂಗ್ಸ್ ತೆರೆಯಿರಿ', 'ಭಾಷೆ ಬದಲಿಸಿ'],
      'te': ['సెట్టింగ్స్', 'సెట్టింగ్స్ తెరవండి', 'సెట్టింగ్స్ చూపించు', 'సారథి సెట్టింగ్స్ తెరవండి', 'భాష మార్చండి'],
      'ml': ['സെറ്റിംഗ്സ്', 'സെറ്റിംഗ്സ് തുറക്കൂ', 'സെറ്റിംഗ്സ് കാണിക്കൂ', 'സാരഥിയുടെ സെറ്റിംഗ്സ് തുറക്കൂ', 'ഭാഷ മാറ്റുക'],
    };
    const phone = {
      'en': [
        'Open Digital Wellbeing in Settings', 'Saarthi, open Digital Wellbeing in Settings',
        'Hey Saarthi open battery settings', 'Open Digital Wellbeing in settings, Saarthi', 'Open display settings',
        'Show storage in settings', 'Open phone settings', 'Open settings and turn on dark mode', 'Camera settings',
      ],
      'ta': ['அமைப்புகளில் பேட்டரியைத் திற', 'டிஸ்ப்ளே செட்டிங்ஸ் திற', 'சாரதி, அமைப்புகளில் சேமிப்பகத்தைக் காட்டு'],
      'hi': ['सेटिंग्स में डिजिटल वेलबीइंग खोलो', 'बैटरी सेटिंग खोलो', 'सारथी, सेटिंग्स में स्टोरेज दिखाओ'],
      'kn': ['ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಬ್ಯಾಟರಿ ತೆರೆಯಿರಿ', 'ಡಿಸ್‌ಪ್ಲೇ ಸೆಟ್ಟಿಂಗ್ಸ್ ತೋರಿಸಿ', 'ಸಾರಥಿ, ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಸ್ಟೋರೇಜ್ ತೋರಿಸಿ'],
      'te': ['సెట్టింగ్స్‌లో బ్యాటరీ తెరవండి', 'డిస్‌ప్లే సెట్టింగ్స్ చూపించు', 'సారథి, సెట్టింగ్స్‌లో స్టోరేజ్ చూపించు'],
      'ml': ['സെറ്റിംഗ്സിൽ ബാറ്ററി തുറക്കൂ', 'ഡിസ്പ്ലേ സെറ്റിംഗ്സ് കാണിക്കൂ', 'സാരഥി, സെറ്റിംഗ്സിൽ സ്റ്റോറേജ് കാണിക്കൂ'],
    };
    for (final lang in own.keys) {
      test('$lang: stays inside Saarthi', () {
        for (final phrase in own[lang]!) {
          expect(matchVoiceScreenTarget(phrase), VoiceScreenTarget.settings, reason: phrase);
        }
      });
      test('$lang: goes to the server', () {
        for (final phrase in phone[lang]!) {
          expect(matchVoiceScreenTarget(phrase), isNull, reason: phrase);
        }
      });
    }
  });

  group('MainScreen local voice routing (en, ta, hi)', () {
    Future<void> submit(WidgetTester tester, String phrase) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: SaarthiTheme.light,
          home: MainScreen(
            accessibilityEnabled: true,
            familyPolling: false,
            backendApi: countingApi(),
            connectivityChecker: () async => true,
          ),
        ),
      );
      await tester.pumpAndSettle();
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), phrase);
      await tester.tap(find.byKey(const Key('main_send_btn')));
      await tester.pumpAndSettle();
    }

    testWidgets('English intents open Medicines, Family, and Settings without backend calls',
        (tester) async {
      await submit(tester, 'show medicines');
      expect(find.byType(MedicinesScreen), findsOneWidget);
      expect(backendUtterances, isEmpty);

      await tester.pageBack();
      await tester.pumpAndSettle();
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'connect family');
      await tester.tap(find.byKey(const Key('main_send_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(FamilyPairScreen), findsOneWidget);
      expect(backendUtterances, isEmpty);

      await tester.pageBack();
      await tester.pumpAndSettle();
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'change language');
      await tester.tap(find.byKey(const Key('main_send_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(PreferencesScreen), findsOneWidget);
      expect(backendUtterances, isEmpty);
    });

    testWidgets('A page of the phone settings is asked from the server', (tester) async {
      await submit(tester, 'Open Digital Wellbeing in Settings');
      expect(find.byType(PreferencesScreen), findsNothing);
      expect(backendUtterances, ['Open Digital Wellbeing in Settings']);
    });

    testWidgets('Tamil intents open Medicines, Family, and Settings', (tester) async {
      appLanguage.value = AppLanguage.ta;
      conversationLanguage.value = AppLanguage.ta;

      await submit(tester, 'மருந்து காட்டு');
      expect(find.byType(MedicinesScreen), findsOneWidget);

      await tester.pageBack();
      await tester.pumpAndSettle();
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'குடும்பத்தை இணை');
      await tester.tap(find.byKey(const Key('main_send_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(FamilyPairScreen), findsOneWidget);

      await tester.pageBack();
      await tester.pumpAndSettle();
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'மொழி மாற்று');
      await tester.tap(find.byKey(const Key('main_send_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(PreferencesScreen), findsOneWidget);
      expect(backendUtterances, isEmpty);
    });

    testWidgets('Hindi intents open Medicines, Family, and Settings', (tester) async {
      appLanguage.value = AppLanguage.hi;
      conversationLanguage.value = AppLanguage.hi;

      await submit(tester, 'दवा दिखाओ');
      expect(find.byType(MedicinesScreen), findsOneWidget);

      await tester.pageBack();
      await tester.pumpAndSettle();
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'परिवार जोड़ो');
      await tester.tap(find.byKey(const Key('main_send_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(FamilyPairScreen), findsOneWidget);

      await tester.pageBack();
      await tester.pumpAndSettle();
      await openMainTypeField(tester);
      await tester.enterText(find.byKey(const Key('main_type_field')), 'धीरे बोलो');
      await tester.tap(find.byKey(const Key('main_send_btn')));
      await tester.pumpAndSettle();
      expect(find.byType(PreferencesScreen), findsOneWidget);
      expect(backendUtterances, isEmpty);
    });
  });
}
