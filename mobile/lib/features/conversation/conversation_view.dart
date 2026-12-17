import 'package:flutter/material.dart';

import '../../companion/med/medicines_screen.dart';
import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/design_tokens.dart';
import '../confirm/confirm_card.dart';
import 'conversation_controller.dart';
import 'conversation_state.dart';

/// Turns a raw step caption ("⋮ → More options", "Settings") into a friendly instruction
/// ("Tap the three dots at the top right", "Tap Settings"). Display only.
String naturalStepText(String caption, AppLanguage lang) {
  var text = caption.replaceAll(RegExp(r'[⋮⁝︙]'), '').replaceAll(RegExp(r'\s*(→|->|>)\s*'), ' ').trim();
  final lower = text.toLowerCase();
  if (lower == 'more options' || lower == 'menu' || caption.contains('⋮')) {
    return pickLang(
      lang,
      en: 'Tap the three dots at the top right',
      ta: 'மேலே வலதுபுறம் உள்ள மூன்று புள்ளிகளைத் தட்டவும்',
      hi: 'ऊपर दाईं ओर तीन बिंदुओं पर दबाएँ',
      kn: 'ಮೇಲೆ ಬಲಭಾಗದಲ್ಲಿರುವ ಮೂರು ಚುಕ್ಕೆಗಳನ್ನು ಒತ್ತಿ',
      te: 'పైన కుడివైపు ఉన్న మూడు చుక్కలను నొక్కండి',
      ml: 'മുകളിൽ വലതുവശത്തെ മൂന്ന് കുത്തുകളിൽ ടാപ്പ് ചെയ്യുക',
    );
  }
  final hasVerb = RegExp(
    r'^(tap|open|turn|choose|select|type|scroll|press|go|pick|swipe|long press|hold)(\s|$)',
    caseSensitive: false,
  ).hasMatch(text);
  if (hasVerb || text.isEmpty) return text;
  return pickLang(
    lang,
    en: 'Tap $text',
    ta: '$text தட்டவும்',
    hi: '$text पर दबाएँ',
    kn: '$text ಒತ್ತಿ',
    te: '$text నొక్కండి',
    ml: '$text ടാപ്പ് ചെയ്യുക',
  );
}

/// Reusable conversation stream: status banners, offline quick guides, message bubbles,
/// and inline confirmation card. Embeds inside a scrollable parent without nested ListViews.
class ConversationView extends StatelessWidget {
  const ConversationView({
    super.key,
    required this.controller,
    required this.lang,
  });

  final ConversationController controller;
  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    final pal = SaarthiPalette.of(context);
    final state = controller.state;
    final apiStatus = controller.api.status;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (apiStatus == BackendStatus.degraded || apiStatus == BackendStatus.rateLimited)
          _StatusBanner(status: apiStatus, lang: lang, pal: pal),
        if (state.isOffline) ...[
          _OfflineBanner(lang: lang, pal: pal),
          const SizedBox(height: SaarthiSpace.sm),
          _OfflinePlansList(lang: lang, onSelect: controller.openOfflinePlan),
        ] else ...[
          for (var i = 0; i < state.messages.length; i++)
            _MessageBubble(
              msg: state.messages[i],
              lang: lang,
              hideActions: identical(state.pendingConfirm?.plan, state.messages[i].plan),
              onStartGuidance: controller.startFloatingGuidance,
              onSelectChip: controller.sendMessage,
              onCancelPlan: () => controller.cancelPlanAt(i),
            ),
          if (state.sending)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: SaarthiSpace.sm),
              child: Align(
                alignment: Alignment.centerLeft,
                child: CircularProgressIndicator(),
              ),
            ),
          if (state.pendingConfirm != null)
            ConfirmCard(
              key: ValueKey('confirm_${state.pendingConfirm!.taskText}'),
              lang: state.pendingConfirm!.lang,
              taskText: state.pendingConfirm!.taskText,
              onYes: controller.confirmYes,
              onNo: controller.confirmNo,
              listenForAnswer: (state.pendingConfirm!.fromVoice || controller.listenForConfirmOverride != null)
                  ? controller.listenForYesNo
                  : null,
            ),
        ],
      ],
    );
  }
}

class _StatusBanner extends StatelessWidget {
  const _StatusBanner({required this.status, required this.lang, required this.pal});

  final BackendStatus status;
  final AppLanguage lang;
  final SaarthiPalette pal;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: SaarthiSpace.sm),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: pal.card,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: pal.divider),
      ),
      child: Text(
        status == BackendStatus.rateLimited
            ? pickLang(
                lang,
                en: 'AI is busy — quick guide mode is active',
                ta: 'AI பிஸியாக உள்ளது — விரைவு வழிகாட்டி முறை செயல்படுகிறது',
                hi: 'AI व्यस्त है — क्विक गाइड मोड सक्रिय है',
                kn: 'AI ಕಾರ್ಯನಿರತವಾಗಿದೆ — ಕ್ವಿಕ್ ಗೈಡ್ ಮೋಡ್ ಚಾಲೂ ಇದೆ',
                te: 'AI బిజీగా ఉంది — క్విక్ గైడ్ మోడ్ ఆన్‌లో ఉంది',
                ml: 'AI തിരക്കിലാണ് — ക്വിക്ക് ഗൈഡ് മോഡ് സജീവമാണ്',
              )
            : pickLang(
                lang,
                en: 'Quick guide mode (AI unavailable right now)',
                ta: 'விரைவு வழிகாட்டி முறை (AI இப்போது கிடைக்கவில்லை)',
                hi: 'क्विक गाइड मोड (AI अभी उपलब्ध नहीं है)',
                kn: 'ಕ್ವಿಕ್ ಗೈಡ್ ಮೋಡ್ (AI ಈಗ ಲಭ್ಯವಿಲ್ಲ)',
                te: 'క్విక్ గైడ్ మోడ్ (AI ఇప్పుడు అందుబాటులో లేదు)',
                ml: 'ക്വിക്ക് ഗൈഡ് മോഡ് (AI ഇപ്പോൾ ലഭ്യമല്ല)',
              ),
        style: TextStyle(fontSize: SaarthiType.body, color: pal.ink),
      ),
    );
  }
}

class _OfflineBanner extends StatelessWidget {
  const _OfflineBanner({required this.lang, required this.pal});

  final AppLanguage lang;
  final SaarthiPalette pal;

  @override
  Widget build(BuildContext context) {
    return Container(
      key: const Key('offline_banner'),
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: pal.surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: pal.primary),
      ),
      child: Row(
        children: [
          Icon(Icons.wifi_off, color: pal.primary, size: 28),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              pickLang(
                lang,
                en: 'I need internet for this. Please check your connection.',
                ta: 'இதற்கு இணையம் தேவை. இணைப்பைச் சரிபார்க்கவும்.',
                hi: 'इसके लिए इंटरनेट चाहिए। कृपया अपना कनेक्शन जाँचें।',
                kn: 'ಇದಕ್ಕೆ ಇಂಟರ್ನೆಟ್ ಬೇಕು. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಂಪರ್ಕ ಪರಿಶೀಲಿಸಿ.',
                te: 'దీనికి ఇంటర్నెట్ కావాలి. దయచేసి మీ కనెక్షన్ చూడండి.',
                ml: 'ഇതിന് ഇന്റർനെറ്റ് വേണം. ദയവായി കണക്ഷൻ നോക്കൂ.',
              ),
              style: TextStyle(fontSize: SaarthiType.body, fontWeight: FontWeight.w600, color: pal.ink),
            ),
          ),
        ],
      ),
    );
  }
}

class _MessageBubble extends StatelessWidget {
  const _MessageBubble({
    required this.msg,
    required this.lang,
    required this.hideActions,
    required this.onStartGuidance,
    this.onSelectChip,
    this.onCancelPlan,
  });

  final ChatMessage msg;
  final AppLanguage lang;
  final bool hideActions;
  final ValueChanged<GuidancePlan> onStartGuidance;
  final ValueChanged<String>? onSelectChip;
  final VoidCallback? onCancelPlan;

  @override
  Widget build(BuildContext context) {
    final align = msg.isUser ? Alignment.centerRight : Alignment.centerLeft;
    final pal = SaarthiPalette.of(context);
    final bg = msg.isUser ? pal.primary : pal.surface;
    final fg = msg.isUser ? pal.onPrimary : pal.ink;

    return Align(
      alignment: align,
      child: Container(
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.85),
        margin: const EdgeInsets.only(bottom: 12),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(18),
          border: msg.isUser ? null : Border.all(color: pal.divider),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(msg.text, style: TextStyle(color: fg, fontSize: SaarthiType.body)),
            if (msg.medicine && !msg.isUser) ...[
              const SizedBox(height: 10),
              ActionChip(
                key: const Key('chat_medicines_chip'),
                materialTapTargetSize: MaterialTapTargetSize.padded,
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                avatar: Icon(Icons.medication_outlined, color: pal.ink),
                label: Text(
                  pickLang(lang, en: 'Medicines', ta: 'மருந்துகள்', hi: 'दवाइयाँ', kn: 'ಔಷಧಿಗಳು', te: 'మందులు', ml: 'മരുന്നുകൾ'),
                  style: TextStyle(fontSize: SaarthiType.body, color: pal.ink),
                ),
                backgroundColor: pal.card,
                side: BorderSide(color: pal.divider),
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(builder: (_) => const MedicinesScreen()),
                ),
              ),
            ],
            if (msg.plan == null && msg.chips.isNotEmpty && onSelectChip != null) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: msg.chips
                    .map(
                      (chip) => ActionChip(
                        materialTapTargetSize: MaterialTapTargetSize.padded,
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                        label: Text(chip, style: TextStyle(fontSize: SaarthiType.body, color: pal.ink)),
                        backgroundColor: pal.card,
                        side: BorderSide(color: pal.divider),
                        onPressed: () => onSelectChip!(chip),
                      ),
                    )
                    .toList(),
              ),
            ],
            if (msg.plan != null) ...[
              const Divider(height: 20),
              Text(
                pickLang(
                  lang,
                  en: "I'll show you each step:",
                  ta: 'ஒவ்வொரு படியையும் காட்டுகிறேன்:',
                  hi: 'मैं हर कदम दिखाऊँगा:',
                  kn: 'ಪ್ರತಿ ಹಂತವನ್ನೂ ತೋರಿಸುತ್ತೇನೆ:',
                  te: 'ప్రతి అడుగూ చూపిస్తాను:',
                  ml: 'ഓരോ ഘട്ടവും കാണിച്ചുതരാം:',
                ),
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: SaarthiType.body, color: fg),
              ),
              const SizedBox(height: 8),
              ...msg.plan!.steps.asMap().entries.map((entry) {
                final idx = entry.key + 1;
                final step = entry.value;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      CircleAvatar(
                        radius: 14,
                        backgroundColor: pal.card,
                        child: Text(
                          '$idx',
                          style: TextStyle(
                            fontSize: SaarthiType.body,
                            fontWeight: FontWeight.bold,
                            color: pal.primary,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          naturalStepText(step.caption, lang),
                          style: TextStyle(fontSize: SaarthiType.body, height: 1.35, color: fg),
                        ),
                      ),
                    ],
                  ),
                );
              }),
              if (!hideActions) ...[
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilledButton.icon(
                      onPressed: () => onStartGuidance(msg.plan!),
                      icon: const Icon(Icons.play_arrow_rounded),
                      label: Text(
                        pickLang(
                          lang,
                          en: 'Start Guidance',
                          ta: 'வழிகாட்டுதலைத் தொடங்கு',
                          hi: 'गाइड शुरू करें',
                          kn: 'ಗೈಡ್ ಶುರು ಮಾಡಿ',
                          te: 'గైడ్ ప్రారంభించండి',
                          ml: 'ഗൈഡ് തുടങ്ങുക',
                        ),
                      ),
                    ),
                    if (onCancelPlan != null)
                      OutlinedButton(
                        onPressed: onCancelPlan,
                        child: Text(
                          pickLang(
                            lang,
                            en: 'Cancel',
                            ta: 'ரத்து',
                            hi: 'रद्द',
                            kn: 'ರದ್ದು',
                            te: 'రద్దు',
                            ml: 'റദ്ദാക്കുക',
                          ),
                        ),
                      ),
                  ],
                ),
              ],
            ],
          ],
        ),
      ),
    );
  }
}

class _OfflinePlansList extends StatelessWidget {
  const _OfflinePlansList({required this.lang, required this.onSelect});

  final AppLanguage lang;
  final ValueChanged<String> onSelect;

  @override
  Widget build(BuildContext context) {
    final cards = <({String title, String subtitle, String prompt, IconData icon})>[
      (
        title: pickLang(lang, en: 'Open Settings', ta: 'Settings திறக்கவும்', hi: 'Settings खोलें', kn: 'Settings ತೆರೆಯಿರಿ', te: 'Settings తెరవండి', ml: 'Settings തുറക്കുക'),
        subtitle: pickLang(lang, en: 'Open phone Settings app', ta: 'போன் அமைப்புகளைத் திறக்க', hi: 'फ़ोन सेटिंग्स खोलें', kn: 'ಫೋನ್ ಸೆಟ್ಟಿಂಗ್ಸ್ ತೆರೆಯಿರಿ', te: 'ఫోన్ సెట్టింగ్స్ తెరవండి', ml: 'ഫോൺ സെറ്റിംഗ്സ് തുറക്കുക'),
        prompt: 'Open Settings',
        icon: Icons.settings_outlined,
      ),
      (
        title: pickLang(lang, en: 'Open WhatsApp', ta: 'WhatsApp திறக்கவும்', hi: 'WhatsApp खोलें', kn: 'WhatsApp ತೆರೆಯಿರಿ', te: 'WhatsApp తెరవండి', ml: 'WhatsApp തുറക്കുക'),
        subtitle: pickLang(lang, en: 'Open WhatsApp messages', ta: 'WhatsApp திறக்க', hi: 'WhatsApp खोलें', kn: 'WhatsApp ಸಂದೇಶಗಳನ್ನು ತೆರೆಯಿರಿ', te: 'WhatsApp సందేశాలు తెరవండి', ml: 'WhatsApp സന്ദേശങ്ങൾ തുറക്കുക'),
        prompt: 'Open WhatsApp',
        icon: Icons.chat_outlined,
      ),
      (
        title: pickLang(lang, en: 'Open YouTube', ta: 'YouTube திறக்கவும்', hi: 'YouTube खोलें', kn: 'YouTube ತೆರೆಯಿರಿ', te: 'YouTube తెరవండి', ml: 'YouTube തുറക്കുക'),
        subtitle: pickLang(lang, en: 'Open YouTube videos', ta: 'YouTube திறக்க', hi: 'YouTube खोलें', kn: 'YouTube ವಿಡಿಯೋಗಳನ್ನು ತೆರೆಯಿರಿ', te: 'YouTube వీడియోలు తెరవండి', ml: 'YouTube വീഡിയോകൾ തുറക്കുക'),
        prompt: 'Open YouTube',
        icon: Icons.play_circle_outline,
      ),
      (
        title: pickLang(lang, en: 'Open Chrome', ta: 'Chrome திறக்கவும்', hi: 'Chrome खोलें', kn: 'Chrome ತೆರೆಯಿರಿ', te: 'Chrome తెరవండి', ml: 'Chrome തുറക്കുക'),
        subtitle: pickLang(lang, en: 'Open web browser', ta: 'இணைய உலாவி திறக்க', hi: 'ब्राउज़र खोलें', kn: 'ಬ್ರೌಸರ್ ತೆರೆಯಿರಿ', te: 'బ్రౌజర్ తెరవండి', ml: 'ബ്രൗസർ തുറക്കുക'),
        prompt: 'Open Chrome',
        icon: Icons.public_outlined,
      ),
      (
        title: pickLang(lang, en: 'Open Camera', ta: 'Camera திறக்கவும்', hi: 'Camera खोलें', kn: 'Camera ತೆರೆಯಿರಿ', te: 'Camera తెరవండి', ml: 'Camera തുറക്കുക'),
        subtitle: pickLang(lang, en: 'Take a photo or video', ta: 'புகைப்படம் எடுக்க', hi: 'फोटो या वीडियो लें', kn: 'ಫೋಟೋ ಅಥವಾ ವಿಡಿಯೋ ತೆಗೆಯಿರಿ', te: 'ఫోటో లేదా వీడియో తీయండి', ml: 'ഫോട്ടോ അല്ലെങ്കിൽ വീഡിയോ എടുക്കുക'),
        prompt: 'Open Camera',
        icon: Icons.camera_alt_outlined,
      ),
    ];
    final pal = SaarthiPalette.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          pickLang(
            lang,
            en: 'Offline quick guides (tap any card):',
            ta: 'ஆஃப்லைன் வழிகாட்டிகள் (அட்டையைத் தட்டவும்):',
            hi: 'ऑफ़लाइन गाइड (किसी भी कार्ड पर दबाएँ):',
            kn: 'ಆಫ್‌ಲೈನ್ ಗೈಡ್‌ಗಳು (ಯಾವುದಾದರೂ ಕಾರ್ಡ್ ಒತ್ತಿ):',
            te: 'ఆఫ్‌లైన్ గైడ్‌లు (ఏదైనా కార్డ్ నొక్కండి):',
            ml: 'ഓഫ്‌ലൈൻ ഗൈഡുകൾ (ഏതെങ്കിലും കാർഡ് ടാപ്പ് ചെയ്യൂ):',
          ),
          style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: pal.ink),
        ),
        const SizedBox(height: 12),
        for (var i = 0; i < cards.length; i++)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Card(
              key: Key('offline_plan_card_$i'),
              color: pal.surface,
              elevation: 0,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(18),
                side: BorderSide(color: pal.divider),
              ),
              child: InkWell(
                borderRadius: BorderRadius.circular(18),
                onTap: () => onSelect(cards[i].prompt),
                child: Padding(
                  padding: const EdgeInsets.all(18),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 24,
                        backgroundColor: pal.card,
                        child: Icon(cards[i].icon, color: pal.primary, size: 28),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              cards[i].title,
                              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: pal.ink),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              cards[i].subtitle,
                              style: TextStyle(fontSize: SaarthiType.body, color: pal.inkMuted),
                            ),
                          ],
                        ),
                      ),
                      Icon(Icons.arrow_forward_ios_rounded, color: pal.primary),
                    ],
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}
