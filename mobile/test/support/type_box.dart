import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

/// Scrolls the home screen's text field (and the send button inside it) into view.
Future<void> openMainTypeField(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(const Key('main_type_field')));
  await tester.pump();
}
