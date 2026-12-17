import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/companion/med/med_bridge.dart';
import 'package:saarthi/companion/med/med_list_report.dart';

void main() {
  var now = DateTime.utc(2026, 12, 12, 10);
  List<MedReminderInfo>? list;
  late List<List<Map<String, Object?>>> sent;
  late bool accept;

  const met = MedReminderInfo(
    id: 'fam_abc123',
    label: 'Metformin',
    times: ['21:00', '08:00'],
    purpose: 'sugar',
    source: 'family',
  );
  const aml = MedReminderInfo(id: 'local_1', label: 'Amlodipine', times: ['07:00']);

  MedListReporter reporter() => MedListReporter(
        clock: () => now,
        read: () async => list,
        send: (m) async {
          sent.add(m);
          return accept;
        },
      );

  setUp(() {
    now = DateTime.utc(2026, 12, 12, 10);
    list = [met, aml];
    sent = [];
    accept = true;
  });

  test('sends name, sorted times, purpose, who added it and on/off only', () async {
    expect(await reporter().tick(), isTrue);
    expect(sent.single, [
      {'id': 'fam_abc123', 'label': 'Metformin', 'times': ['08:00', '21:00'], 'purpose': 'sugar', 'source': 'family', 'active': true},
      {'id': 'local_1', 'label': 'Amlodipine', 'times': ['07:00'], 'purpose': null, 'source': 'local', 'active': true},
    ]);
  });

  test('sends nothing while family sharing is off', () async {
    list = null;
    expect(await reporter().tick(), isFalse);
    expect(sent, isEmpty);
  });

  test('does not resend an unchanged list, but sends a change at once', () async {
    final r = reporter();
    await r.tick();
    now = now.add(const Duration(minutes: 1));
    expect(await r.tick(), isFalse);
    list = [met];
    expect(await r.tick(), isTrue);
    expect(sent.last.single['label'], 'Metformin');
  });

  test('sends an empty list when the last medicine is removed', () async {
    final r = reporter();
    await r.tick();
    list = [];
    expect(await r.tick(), isTrue);
    expect(sent.last, isEmpty);
  });

  test('resends after resendEvery, and waits retryAfter after a failure', () async {
    final r = reporter();
    await r.tick();
    now = now.add(const Duration(minutes: 31));
    expect(await r.tick(), isTrue);
    accept = false;
    list = [aml];
    expect(await r.tick(), isFalse);
    accept = true;
    now = now.add(const Duration(minutes: 1));
    expect(await r.tick(), isFalse);
    expect(sent, hasLength(3));
    now = now.add(const Duration(minutes: 5));
    expect(await r.tick(), isTrue);
  });
}
