import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/preferences/widget_gallery_screen.dart';

void main() {
  final pinned = <String>[];
  var allowed = true;

  setUp(() {
    pinned.clear();
    allowed = true;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(const MethodChannel('ai.saarthi/host'), (call) async {
      if (call.method != 'actionPinWidget') return null;
      pinned.add((call.arguments as Map)['kind'] as String);
      return allowed;
    });
  });
  tearDown(ActionMode.reset);

  Future<void> tapAdd(WidgetTester tester, HomeWidget w) async {
    final button = find.byKey(Key('add_widget_${w.code}'));
    await tester.scrollUntilVisible(button, 150, scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
  }

  testWidgets('each button asks the phone for its own widget', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: WidgetGalleryScreen(lang: AppLanguage.en)));
    for (final w in HomeWidget.values) {
      await tapAdd(tester, w);
    }
    expect(pinned, ['talk', 'mode', 'shortcuts', 'small']);
    expect(find.byType(SnackBar), findsNothing);
  });

  testWidgets('a screen reader finds each add button by itself, with the widget it adds', (tester) async {
    final semantics = tester.ensureSemantics();
    await tester.pumpWidget(const MaterialApp(home: WidgetGalleryScreen(lang: AppLanguage.en)));
    expect(
      tester.getSemantics(find.bySemanticsLabel('Add to home screen: Tap to talk')),
      isSemantics(label: 'Add to home screen: Tap to talk', isButton: true, hasTapAction: true),
    );
    semantics.dispose();
  });

  testWidgets('when the home screen refuses, it says how to add one by hand', (tester) async {
    allowed = false;
    await tester.pumpWidget(const MaterialApp(home: WidgetGalleryScreen(lang: AppLanguage.en)));
    await tapAdd(tester, HomeWidget.talk);
    expect(find.textContaining('tap Widgets, then Saarthi'), findsOneWidget);
  });

  testWidgets('settings opens the list, only in the build that has widgets', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: HomeWidgetsSettingsTile(lang: AppLanguage.en))));
    expect(find.byKey(const Key('settings_home_widgets')), findsNothing);
    ActionMode.available.value = true;
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('settings_home_widgets')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('widget_gallery')), findsOneWidget);
  });

  for (final lang in AppLanguage.values) {
    testWidgets('fits a small phone with large text in ${lang.code}', (tester) async {
      tester.view.physicalSize = const Size(320, 640);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(MaterialApp(
        home: MediaQuery(
          data: const MediaQueryData(size: Size(320, 640), textScaler: TextScaler.linear(1.6)),
          child: WidgetGalleryScreen(lang: lang),
        ),
      ));
      await tapAdd(tester, HomeWidget.small);
      expect(tester.takeException(), isNull);
    });
  }
}
