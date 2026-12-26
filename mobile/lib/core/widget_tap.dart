import 'action_mode.dart';

/// The buttons a home screen widget has. The same fixed list as WidgetTap.kt: change both together.
enum WidgetAction {
  talk('talk'),
  openApp('open_app'),
  message('message'),
  call('call'),
  event('event');

  const WidgetAction(this.code);

  final String code;
}

/// One tap on a home screen widget. At least one of the two is set.
class WidgetTap {
  const WidgetTap({this.action, this.mode});

  final WidgetAction? action;
  final AssistMode? mode;

  /// Null unless every value given is on the list.
  static WidgetTap? from(Map<String, String?>? raw) {
    final action = raw?['action'];
    final mode = raw?['mode'];
    if (action == null && mode == null) return null;
    final knownAction = WidgetAction.values.where((a) => a.code == action).firstOrNull;
    final knownMode = AssistMode.values.where((m) => m.name == mode).firstOrNull;
    if (action != null && knownAction == null || mode != null && knownMode == null) return null;
    return WidgetTap(action: knownAction, mode: knownMode);
  }
}
