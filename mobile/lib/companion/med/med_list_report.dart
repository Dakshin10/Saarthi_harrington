import 'med_bridge.dart';

/// Tells the family which medicines are saved on this phone, for the website's medicine list.
/// Sends the whole list when it changes, and again every [resendEvery] so a new pairing gets it.
/// [read] returns null when the list must not be shared (family sharing is off): nothing is sent.
/// After a failed send (not paired, offline) it waits [retryAfter] before trying again.
class MedListReporter {
  MedListReporter({
    required this.read,
    required this.send,
    DateTime Function()? clock,
    this.resendEvery = const Duration(minutes: 30),
    this.retryAfter = const Duration(minutes: 5),
  }) : _clock = clock ?? DateTime.now;

  final Future<List<MedReminderInfo>?> Function() read;
  final Future<bool> Function(List<Map<String, Object?>> medicines) send;
  final Duration resendEvery;
  final Duration retryAfter;
  final DateTime Function() _clock;

  String? _sent;
  DateTime? _sentAt;
  DateTime? _failedAt;

  /// The fields the family sees. No doses, notes or anything else the engine keeps.
  static Map<String, Object?> toWire(MedReminderInfo m) => {
        'id': m.id,
        'label': m.label,
        'times': [...m.times]..sort(),
        'purpose': m.purpose,
        'source': m.source == 'family' ? 'family' : 'local',
        'active': m.active,
      };

  /// One check; returns true when a list was sent and accepted.
  Future<bool> tick() async {
    final now = _clock();
    if (_failedAt != null && now.difference(_failedAt!) < retryAfter) return false;
    final list = await read();
    if (list == null) return false;
    final wire = list.map(toWire).toList();
    final sig = wire.toString();
    final fresh = _sentAt != null && now.difference(_sentAt!) < resendEvery;
    if (fresh && sig == _sent) return false;
    final ok = await send(wire);
    if (ok) {
      _sent = sig;
      _sentAt = now;
      _failedAt = null;
    } else {
      _failedAt = now;
    }
    return ok;
  }
}
