import '../../core/app_language.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/starter_curriculum.dart';

/// alreadyDone (Phase 1b B2): the goal was true before guidance started. A success, not practice.
enum TaskOutcomeKind { verified, alreadyDone, unverified, stopped }

/// One finished guide, as stored on the phone (U15). Only a short task label, the app and the
/// outcome; never transcripts or screen content.
class TaskOutcomeItem {
  const TaskOutcomeItem({
    required this.taskLabel,
    required this.appName,
    required this.outcome,
    required this.completed,
    this.kind,
    this.at,
    this.taskId,
  });

  factory TaskOutcomeItem.fromMap(Map<dynamic, dynamic> m) {
    final kind = switch (m['outcome']) {
      'VERIFIED' => TaskOutcomeKind.verified,
      'ALREADY_DONE' => TaskOutcomeKind.alreadyDone,
      'UNVERIFIED' => TaskOutcomeKind.unverified,
      _ => TaskOutcomeKind.stopped,
    };
    final ms = m['at'];
    final rawTaskId = m['taskId'];
    return TaskOutcomeItem(
      taskLabel: (m['label'] as String?)?.trim() ?? '',
      appName: appNameForPackage(m['package'] as String?),
      outcome: kind.name,
      completed: kind == TaskOutcomeKind.verified,
      kind: kind,
      at: ms is int && ms > 0 ? DateTime.fromMillisecondsSinceEpoch(ms) : null,
      taskId: rawTaskId is String && rawTaskId.trim().isNotEmpty ? rawTaskId.trim() : null,
    );
  }

  final String taskLabel;
  final String appName;
  final String outcome;
  final bool completed;
  final TaskOutcomeKind? kind;
  final DateTime? at;
  final String? taskId;

  TaskOutcomeKind get effectiveKind =>
      kind ?? (completed ? TaskOutcomeKind.verified : TaskOutcomeKind.stopped);

  /// Resolves the task title for display in chips; prefers localized curriculum title when taskId matches.
  String titleFor(AppLanguage lang) {
    if (taskId != null) {
      for (final task in StarterCurriculum.items) {
        if (task.id == taskId) return task.titleFor(lang);
      }
    }
    return taskLabel;
  }
}

/// Friendly names for common packages; unknown packages show no app name rather than a raw id.
String appNameForPackage(String? pkg) => switch (pkg) {
      'com.android.settings' => 'Settings',
      'com.whatsapp' => 'WhatsApp',
      'com.google.android.youtube' => 'YouTube',
      'com.android.chrome' => 'Chrome',
      'com.google.android.deskclock' => 'Clock',
      'com.google.android.dialer' => 'Phone',
      'com.google.android.apps.messaging' => 'Messages',
      'com.google.android.GoogleCamera' => 'Camera',
      'com.google.android.apps.photos' => 'Photos',
      _ => '',
    };

/// Loads and clears on-device task outcome history (no transcripts).
class TaskHistoryStore {
  TaskHistoryStore._();

  static Future<List<TaskOutcomeItem>> load() async =>
      (await SaarthiBridge.getTaskOutcomes()).map(TaskOutcomeItem.fromMap).toList();

  static Future<void> clear() => SaarthiBridge.clearTaskOutcomes();
}
