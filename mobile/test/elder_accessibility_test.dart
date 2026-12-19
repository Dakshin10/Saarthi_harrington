import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:saarthi/companion/companion_bridge.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/main/main_screen.dart';

import 'support/type_box.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    appLanguage.value = AppLanguage.en;
    ConversationController.shared.reset();
    CompanionBridge.familyConnected.value = false;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
      const MethodChannel('ai.saarthi/host'),
      (call) async => call.method == 'getTaskOutcomes' ? <dynamic>[] : null,
    );
  });

  testWidgets('MainScreen satisfies >=48dp targets, 2.0x text scale, and Ready status',
      (tester) async {
    await tester.pumpWidget(
      const MediaQuery(
        data: MediaQueryData(textScaler: TextScaler.linear(2.0), size: Size(390, 844)),
        child: MaterialApp(home: MainScreen(accessibilityEnabled: true, familyPolling: false)),
      ),
    );
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.byKey(const Key('home_ready_badge')), findsOneWidget);

    final chipSize = tester.getSize(find.byKey(const Key('home_language_chip')));
    expect(chipSize.height, greaterThanOrEqualTo(48.0));

    final scrollable = find.byType(Scrollable).first;
    await tester.scrollUntilVisible(find.byKey(const Key('primary_action')), 150, scrollable: scrollable);
    final talkSize = tester.getSize(find.byKey(const Key('primary_action')));
    expect(talkSize.height, greaterThanOrEqualTo(48.0));

    for (final key in ['main_mic_btn', 'main_keyboard_btn', 'main_settings_btn']) {
      expect(tester.getSize(find.byKey(Key(key), skipOffstage: false)).shortestSide, greaterThanOrEqualTo(48.0));
    }
    await openMainTypeField(tester);
    final sendSize = tester.getSize(find.byKey(const Key('main_send_btn')));
    expect(sendSize.height, greaterThanOrEqualTo(48.0));

    await tester.scrollUntilVisible(find.byKey(const Key('main_medicines_card')), 150, scrollable: scrollable);
    final medCardSize = tester.getSize(find.byKey(const Key('main_medicines_card')));
    expect(medCardSize.height, greaterThanOrEqualTo(56.0));
  });
}
