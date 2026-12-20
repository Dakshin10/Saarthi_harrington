import 'package:flutter/widgets.dart';

import 'backend_api.dart';

/// The last few requests of one conversation, sent when a new backend session starts.
///
/// Only requests that went to the backend are kept. Medicine questions are answered on the phone
/// and never get here. Numbers are masked before they are stored, and nothing is written to disk.
@immutable
class ConversationContext {
  const ConversationContext({this.requests = const [], this.previousGoal, this.previousApp, this.updatedAt});

  static const int _maxRequests = 3;
  static const int _maxChars = 120;

  /// After this long, "bigger" no longer means the earlier task.
  static const Duration maxAge = Duration(minutes: 10);
  static final RegExp _longNumber = RegExp(r'\d(?:[\s-]?\d){3,}');
  static final RegExp _spaces = RegExp(r'\s+');

  final List<String> requests;
  final String? previousGoal;
  final String? previousApp;
  final DateTime? updatedAt;

  bool get isEmpty => requests.isEmpty && previousGoal == null;

  bool _isStale(DateTime now) => updatedAt != null && now.difference(updatedAt!) > maxAge;

  /// Adds one request and, when it led to a guide, remembers the task.
  ConversationContext after(String request, {required GuidancePlan plan, required DateTime now}) {
    final base = _isStale(now) ? const ConversationContext() : this;
    final startsTask = plan.steps.isNotEmpty || plan.isLiveAgent;
    final kept = [...base.requests, _clean(request)].where((r) => r.isNotEmpty).toList(growable: false);
    return ConversationContext(
      requests: kept.length > _maxRequests ? kept.sublist(kept.length - _maxRequests) : kept,
      previousGoal: startsTask ? _clean(plan.goal ?? request) : base.previousGoal,
      previousApp: startsTask ? plan.appPackage : base.previousApp,
      updatedAt: now,
    );
  }

  /// The optional fields of `POST /v1/sessions`.
  Map<String, Object> toJson(DateTime now) => _isStale(now)
      ? const {}
      : {
          if (requests.isNotEmpty) 'recent_requests': requests,
          if (previousGoal != null) 'previous_goal': previousGoal!,
          if (previousApp != null) 'previous_app': previousApp!,
        };

  static String _clean(String raw) {
    final masked = raw.trim().replaceAll(_spaces, ' ').replaceAll(_longNumber, '[num]');
    return masked.characters.take(_maxChars).toString();
  }
}
