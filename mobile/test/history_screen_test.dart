import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/features/history/task_history_store.dart';

/// U15: On-device task history store (never transcripts).
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async => call.method == 'getTaskOutcomes'
          ? [
              {'label': 'Turn on Wi-Fi', 'package': 'com.android.settings', 'outcome': 'VERIFIED', 'at': 1000},
              {'label': 'Send a photo', 'package': 'com.whatsapp', 'outcome': 'UNVERIFIED', 'at': 900},
            ]
          : null,
    );
  });

  test('TaskHistoryStore loads TaskOutcomeItems and maps outcomes cleanly', () async {
    final items = await TaskHistoryStore.load();
    expect(items.length, 2);
    expect(items[0].taskLabel, 'Turn on Wi-Fi');
    expect(items[0].appName, 'Settings');
    expect(items[0].effectiveKind, TaskOutcomeKind.verified);
    expect(items[1].effectiveKind, TaskOutcomeKind.unverified);
  });

  test('ALREADY_DONE is a success of its own kind, never a failure', () {
    final item = TaskOutcomeItem.fromMap({
      'label': 'Turn on Wi-Fi',
      'package': 'com.android.settings',
      'outcome': 'ALREADY_DONE',
      'at': 0,
    });
    expect(item.effectiveKind, TaskOutcomeKind.alreadyDone);
    expect(item.completed, isFalse);
  });

  test('fromMap tolerates missing fields', () {
    final i = TaskOutcomeItem.fromMap({'label': 'x', 'outcome': 'nonsense'});
    expect(i.kind, TaskOutcomeKind.stopped);
    expect(i.completed, isFalse);
  });
}
