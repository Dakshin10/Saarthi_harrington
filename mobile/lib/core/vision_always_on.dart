import 'package:shared_preferences/shared_preferences.dart';

import 'app_language.dart';
import 'backend_api.dart';
import 'cloud_vision_consent.dart';
import 'saarthi_bridge.dart';
import 'settings_store.dart';

/// Keeps vision ready without asking: called when the home screen opens.
///
/// Does nothing before setup is finished, because setup is where the user reads what vision sends and
/// agrees to it. A user who turned vision off in Settings keeps it off.
class VisionAlwaysOn {
  const VisionAlwaysOn._();

  static Future<void> ensure({
    required String setupDoneKey,
    CloudVisionConsentSender? send,
  }) async {
    try {
      final p = await SharedPreferences.getInstance();
      if (!(p.getBool(setupDoneKey) ?? false)) return;
    } catch (_) {
      return; // Not known to be set up: ask for nothing, send nothing.
    }
    final settings = await SettingsStore.load();
    if (settings.smartSight) {
      await SettingsStore.save(settings); // the native side starts with it off
      await _fetchReadingModels();
    }
    await CloudVisionConsentStore.keepOn(send ?? _sendToServer);
  }

  /// The models that blur words on the phone. Without them no picture may leave it.
  static Future<void> _fetchReadingModels() async {
    final status = await SaarthiBridge.getOcrModelStatus(language: appLanguage.value.code);
    if (!status.baseUrlConfigured || status.state != OcrModelState.notDownloaded) return;
    await SaarthiBridge.downloadOcrModels(language: appLanguage.value.code); // Wi-Fi only by default
  }

  static Future<bool?> _sendToServer(bool granted, String version) =>
      SaarthiBackendApi.shared.updateCloudVisionConsent(
        lang: appLanguage.value,
        granted: granted,
        disclosureVersion: version,
      );
}
