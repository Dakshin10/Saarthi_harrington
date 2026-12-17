import 'package:flutter/foundation.dart';

import '../../core/app_language.dart';
import '../../core/backend_api.dart';

@immutable
class ChatMessage {
  const ChatMessage({
    required this.isUser,
    required this.text,
    this.plan,
    this.chips = const [],
    this.medicine = false,
  });

  final bool isUser;
  final String text;
  final GuidancePlan? plan;
  final List<String> chips;

  /// A reply the phone gave from saved medicines: shows a "Medicines" chip to open that screen.
  final bool medicine;
}

@immutable
class PendingConfirmation {
  const PendingConfirmation({
    required this.plan,
    required this.taskText,
    required this.fromVoice,
    required this.lang,
  });

  final GuidancePlan plan;
  final String taskText;
  final bool fromVoice;
  final AppLanguage lang;
}

@immutable
class ConversationState {
  const ConversationState({
    this.messages = const [],
    this.sending = false,
    this.listening = false,
    this.transcribing = false,
    this.voiceMode = false,
    this.isOffline = false,
    this.pendingConfirm,
  });

  final List<ChatMessage> messages;
  final bool sending;
  final bool listening;
  final bool transcribing;
  final bool voiceMode;
  final bool isOffline;
  final PendingConfirmation? pendingConfirm;

  ConversationState copyWith({
    List<ChatMessage>? messages,
    bool? sending,
    bool? listening,
    bool? transcribing,
    bool? voiceMode,
    bool? isOffline,
    PendingConfirmation? pendingConfirm,
    bool clearPendingConfirm = false,
  }) {
    return ConversationState(
      messages: messages ?? this.messages,
      sending: sending ?? this.sending,
      listening: listening ?? this.listening,
      transcribing: transcribing ?? this.transcribing,
      voiceMode: voiceMode ?? this.voiceMode,
      isOffline: isOffline ?? this.isOffline,
      pendingConfirm: clearPendingConfirm ? null : (pendingConfirm ?? this.pendingConfirm),
    );
  }
}
