import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/features/conversation/request_kind.dart';

void main() {
  test('a request is a request, with a greeting before it or a question mark after it', () {
    for (final said in [
      'Hey, open YouTube', 'Hi, turn on the torch', 'Turn on Bluetooth?', 'hello saarthi, call Ravi', 'Hello open WhatsApp',
      'open YouTube', 'help me write an email', 'how do I turn on the torch?', 'Can you open Gmail?', 'வணக்கம், YouTube திற',
      'Please set an alarm for 6 am?', 'Good morning, play a song',
    ]) {
      expect(RequestKind.justAsks(said), isFalse, reason: said);
    }
  });

  test('a question about this phone is shown on the phone', () {
    for (final said in [
      'What Android version is my phone?', 'Is my Bluetooth on?', 'How much battery left?', 'Is Wi-Fi on?', 'Hey, why is my screen so dark?',
      'What is using the storage on this phone?',
    ]) {
      expect(RequestKind.justAsks(said), isFalse, reason: said);
    }
  });

  test('general questions and small talk are answered in words', () {
    for (final said in [
      'who is the prime minister of Japan', 'Hey, what is the time in London?', 'hello', 'Hi!', 'Hello Saarthi', 'thank you',
      'Is it going to rain today?', 'what is diabetes',
    ]) {
      expect(RequestKind.justAsks(said), isTrue, reason: said);
    }
  });

  test('the greeting is taken off, but never the whole request', () {
    expect(RequestKind.withoutGreeting('Hey, open YouTube'), 'open YouTube');
    expect(RequestKind.withoutGreeting('Hello Saarthi, turn on Bluetooth?'), 'turn on Bluetooth?');
    expect(RequestKind.withoutGreeting('hello'), 'hello');
    expect(RequestKind.withoutGreeting('Hi!'), 'Hi!');
    expect(RequestKind.withoutGreeting('Send hi to Ravi'), 'Send hi to Ravi');
    expect(RequestKind.withoutGreeting('Hindi songs on YouTube'), 'Hindi songs on YouTube');
  });
}
