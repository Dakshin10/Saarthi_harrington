import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/widget_tap.dart';
import 'package:saarthi/features/main/widget_request.dart';

void main() {
  void expectAll(WidgetAction action, AppLanguage lang, Map<String, String> cases) => cases.forEach(
      (said, request) => expect(widgetRequest(action, said, lang), request, reason: '"$said" after ${action.code}'));

  test('a short English answer becomes a full request', () {
    expectAll(WidgetAction.openApp, AppLanguage.en, {
      'YouTube': 'Open YouTube',
      'youtube.': 'Open youtube',
      'Play Store': 'Open Play Store',
      'BookMyShow': 'Open BookMyShow',
      'phone': 'Open phone',
      'Messages': 'Open Messages',
    });
    expectAll(WidgetAction.call, AppLanguage.en, {
      'Ravi': 'Call Ravi',
      'my son': 'Call my son',
      'to Ravi Kumar': 'Call Ravi Kumar',
    });
    expectAll(WidgetAction.message, AppLanguage.en, {
      'Ravi': 'Message Ravi',
      'Ravi, I will be late': 'Message Ravi saying I will be late',
      'Ravi that I will be late': 'Message Ravi saying I will be late',
      'Ravi saying happy birthday': 'Message Ravi saying happy birthday',
      "Ravi I'm at home": "Message Ravi saying I'm at home",
      'my son please come home': 'Message my son saying please come home',
      'Ravi Kumar': 'Message Ravi Kumar',
    });
    expectAll(WidgetAction.event, AppLanguage.en, {
      'Doctor tomorrow at 5 pm': 'Add an event Doctor tomorrow at 5 pm',
      "it's a doctor visit tomorrow at 5 pm": 'Add an event doctor visit tomorrow at 5 pm',
      'an event called Dentist on 14 March': 'Add an event Dentist on 14 March',
      'Call with Ravi tomorrow at 5 pm': 'Add an event Call with Ravi tomorrow at 5 pm',
    });
  });

  test('a full request is sent as it is', () {
    for (final action in [WidgetAction.openApp, WidgetAction.message, WidgetAction.call, WidgetAction.event]) {
      for (final said in ['Open YouTube', 'Turn on Bluetooth', 'please open YouTube', 'Set an alarm for 6 am']) {
        expect(widgetRequest(action, said, AppLanguage.en), said);
      }
    }
    expect(widgetRequest(WidgetAction.message, "Tell Ravi I'm late", AppLanguage.en), "Tell Ravi I'm late");
    expect(widgetRequest(WidgetAction.openApp, 'What is Bluetooth?', AppLanguage.en), 'What is Bluetooth?');
    expect(widgetRequest(WidgetAction.openApp, 'यूट्यूब खोलो', AppLanguage.hi), 'यूट्यूब खोलो');
    expect(widgetRequest(WidgetAction.call, 'ரவியை அழை', AppLanguage.ta), 'ரவியை அழை');
    expect(widgetRequest(WidgetAction.openApp, 'Turn on Bluetooth', AppLanguage.ta), 'Turn on Bluetooth');
  });

  test('in the other languages the sentence is built in that language', () {
    expectAll(WidgetAction.openApp, AppLanguage.ta, {'YouTube': 'YouTube திற'});
    expectAll(WidgetAction.openApp, AppLanguage.hi, {'YouTube': 'YouTube खोलो'});
    expectAll(WidgetAction.openApp, AppLanguage.kn, {'YouTube': 'YouTube ತೆರೆಯಿರಿ'});
    expectAll(WidgetAction.openApp, AppLanguage.te, {'YouTube': 'YouTube తెరవండి'});
    expectAll(WidgetAction.openApp, AppLanguage.ml, {'YouTube': 'YouTube തുറക്കൂ'});
    expectAll(WidgetAction.call, AppLanguage.hi, {'रवि': 'रवि को कॉल करो', 'रवि को': 'रवि को कॉल करो'});
    expectAll(WidgetAction.call, AppLanguage.ta, {'ரவி': 'ரவிக்கு கால் செய்', 'ரவிக்கு': 'ரவிக்கு கால் செய்'});
    expectAll(WidgetAction.message, AppLanguage.hi, {
      'रवि': 'रवि को मैसेज भेजो',
      'रवि को मैं आ रहा हूँ': 'रवि को मैसेज भेजो: मैं आ रहा हूँ',
    });
    expectAll(WidgetAction.message, AppLanguage.ta, {'ரவிக்கு நான் வருகிறேன்': 'ரவிக்கு செய்தி அனுப்பு: நான் வருகிறேன்'});
    expectAll(WidgetAction.event, AppLanguage.hi, {'डॉक्टर कल शाम 5 बजे': 'Add an event डॉक्टर कल शाम 5 बजे'});
    expectAll(WidgetAction.event, AppLanguage.kn, {'ಡಾಕ್ಟರ್ ನಾಳೆ': 'ಕ್ಯಾಲೆಂಡರ್‌ಗೆ ಡಾಕ್ಟರ್ ನಾಳೆ ಸೇರಿಸಿ'});
  });

  test('talk has no question, every other button has one in each language', () {
    for (final lang in AppLanguage.values) {
      expect(widgetQuestion(WidgetAction.talk, lang), isNull);
      for (final action in WidgetAction.values.where((a) => a != WidgetAction.talk)) {
        expect(widgetQuestion(action, lang), isNotEmpty);
      }
    }
    expect(widgetQuestion(WidgetAction.openApp, AppLanguage.en), 'Which app should I open?');
    expect(widgetQuestion(WidgetAction.message, AppLanguage.en), 'Who should I message, and what should I say?');
    expect(widgetQuestion(WidgetAction.call, AppLanguage.en), 'Who do you want to call?');
    expect(widgetQuestion(WidgetAction.event, AppLanguage.en), 'What is the event, and when?');
  });
}
