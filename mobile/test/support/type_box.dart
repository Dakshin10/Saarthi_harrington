import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

/// Opens the home screen's text field with the keyboard button, unless it is already open.
Future<void> openMainTypeField(WidgetTester tester) async {
  if (find.byKey(const Key('main_type_field')).evaluate().isNotEmpty) return;
  await tester.tap(find.byKey(const Key('main_keyboard_btn')));
  await tester.pump();
}
