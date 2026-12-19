import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/step_checklist.dart';
import 'package:saarthi/features/voice_session/action_plan.dart';

import 'support/voice_screens.dart';

/// The steps shown in the voice screen just before Action Mode leaves for the other app.
void main() {
  tearDown(ActionMode.reset);

  test('a WhatsApp message shows the message steps and ends with asking first', () {
    final steps = actionPlanSteps('Send good morning to Ravi on WhatsApp', AppLanguage.en, started: true);
    expect(steps.map((s) => s.label),
        ['Opening WhatsApp', 'Selecting the chat', 'Typing the message', 'Asking you before sending']);
    expect(steps.map((s) => s.mark), [StepMark.current, StepMark.pending, StepMark.pending, StepMark.pending]);
  });

  test('nothing is shown as under way before the run starts', () {
    final steps = actionPlanSteps('add a meeting tomorrow', AppLanguage.en, started: false);
    expect(steps, hasLength(3));
    expect(steps.every((s) => s.mark == StepMark.pending), isTrue);
    expect(steps.last.label, contains('Asking you before'));
  });

  test('"open WhatsApp" is not a message', () {
    expect(actionPlanSteps('open WhatsApp', AppLanguage.en, started: false), hasLength(3));
  });

  test('every language has its own lines', () {
    for (final lang in AppLanguage.values.where((l) => l != AppLanguage.en)) {
      for (final goal in ['send hi on whatsapp', 'open the camera']) {
        final en = actionPlanSteps(goal, AppLanguage.en, started: false);
        final own = actionPlanSteps(goal, lang, started: false);
        expect(own.length, en.length);
        for (var i = 0; i < en.length; i++) {
          expect(own[i].label, isNot(en[i].label), reason: '$lang line $i');
        }
      }
    }
  });

  testWidgets('the voice screen shows the plan only when Action Mode starts a task', (tester) async {
    appLanguage.value = AppLanguage.en;
    await tester.pumpWidget(MaterialApp(home: voiceStartingAction(AppLanguage.en)));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byKey(const Key('voice_action_plan')), findsOneWidget);
    // The header names the mode, and so does the panel above the steps.
    expect(find.text('Action Mode'), findsNWidgets(2));
    expect(find.byKey(const Key('voice_guide_panel')), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());

    ActionMode.reset();
    await tester.pumpWidget(MaterialApp(home: voiceConfirming(AppLanguage.en)));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byKey(const Key('voice_action_plan')), findsNothing);
    expect(find.text('Action Mode'), findsNothing);
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(seconds: 1));
  });

  testWidgets('"No" sits left of "Yes" on the question card', (tester) async {
    appLanguage.value = AppLanguage.en;
    await tester.pumpWidget(MaterialApp(home: voiceConfirming(AppLanguage.en)));
    await tester.pump(const Duration(milliseconds: 300));
    final yes = tester.getRect(find.byKey(const Key('voice_session_choice_0')));
    final no = tester.getRect(find.byKey(const Key('voice_session_choice_1')));
    expect(no.right, lessThan(yes.left));
    expect(yes.height, greaterThanOrEqualTo(56));
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pump(const Duration(seconds: 1));
  });
}
