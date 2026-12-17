import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/companion/med/med_bridge.dart';
import 'package:saarthi/companion/med/medicines_screen.dart';

void main() {
  const met = MedReminderInfo(
    id: 'fam_abc123',
    label: 'Metformin',
    times: ['21:00', '08:00'],
    purpose: 'sugar',
    source: 'family',
  );
  const aml = MedReminderInfo(id: 'local_1', label: 'Amlodipine', times: ['07:00'], purpose: 'bp');

  testWidgets('lists each medicine with times, purpose and who added it', (tester) async {
    await tester.pumpWidget(MaterialApp(home: MedicinesScreen(load: () async => [met, aml])));
    await tester.pumpAndSettle();
    expect(find.text('Amlodipine'), findsOneWidget);
    expect(find.text('Metformin'), findsOneWidget);
    expect(find.text('08:00, 21:00'), findsOneWidget);
    expect(find.text('Sugar'), findsOneWidget);
    expect(find.text('Added by family'), findsOneWidget);
    expect(find.text('Added by you'), findsOneWidget);
    // Earliest first.
    expect(tester.getTopLeft(find.text('Amlodipine')).dy, lessThan(tester.getTopLeft(find.text('Metformin')).dy));
  });

  testWidgets('shows a hint when there are no medicines', (tester) async {
    await tester.pumpWidget(MaterialApp(home: MedicinesScreen(load: () async => const [])));
    await tester.pumpAndSettle();
    expect(find.textContaining('No medicines yet'), findsOneWidget);
  });

  testWidgets('remove asks first, then removes and reloads', (tester) async {
    var items = [met, aml];
    final removed = <String>[];
    await tester.pumpWidget(MaterialApp(
      home: MedicinesScreen(
        load: () async => items,
        remove: (id) async {
          removed.add(id);
          items = items.where((m) => m.id != id).toList();
          return true;
        },
      ),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('med_card_remove_local_1')));
    await tester.pumpAndSettle();
    expect(find.text('Remove Amlodipine?'), findsOneWidget);
    await tester.tap(find.text('Keep'));
    await tester.pumpAndSettle();
    expect(removed, isEmpty);
    await tester.tap(find.byKey(const Key('med_card_remove_local_1')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('med_remove_yes')));
    await tester.pumpAndSettle();
    expect(removed, ['local_1']);
    expect(find.text('Amlodipine'), findsNothing);
  });

  testWidgets('add reloads the list after a save', (tester) async {
    var items = <MedReminderInfo>[];
    await tester.pumpWidget(MaterialApp(
      home: MedicinesScreen(
        load: () async => items,
        add: (_, __) async {
          items = [aml];
          return true;
        },
      ),
    ));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('medicines_add')));
    await tester.pumpAndSettle();
    expect(find.text('Amlodipine'), findsOneWidget);
  });
}
