import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';
import '../../core/saarthi_ui.dart';
import 'med_add_dialog.dart';
import 'med_bridge.dart';

/// Every medicine saved on this phone: name, times, what it is for and who added it (her or
/// the family), with Add and Remove. Opened from the Home tile. While family sharing is on,
/// the family website shows the same list.
class MedicinesScreen extends StatefulWidget {
  const MedicinesScreen({super.key, this.load, this.remove, this.add});

  /// Test seams; the phone's reminder engine by default.
  final Future<List<MedReminderInfo>> Function()? load;
  final Future<bool> Function(String id)? remove;
  final Future<bool> Function(BuildContext context, AppLanguage lang)? add;

  @override
  State<MedicinesScreen> createState() => _MedicinesScreenState();
}

class _MedicinesScreenState extends State<MedicinesScreen> {
  List<MedReminderInfo>? _items;

  @override
  void initState() {
    super.initState();
    _reload();
  }

  static String _firstTime(MedReminderInfo m) => m.times.isEmpty ? '99:99' : ([...m.times]..sort()).first;

  Future<void> _reload() async {
    final items = await (widget.load ?? MedBridge.list)();
    if (!mounted) return;
    setState(() => _items = [...items]..sort((a, b) => _firstTime(a).compareTo(_firstTime(b))));
  }

  Future<void> _add(AppLanguage lang) async {
    final saved = await (widget.add ?? addMedicineReminder)(context, lang);
    if (saved) await _reload();
  }

  Future<void> _remove(AppLanguage lang, MedReminderInfo m) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(pickLang(lang,
            en: 'Remove ${m.label}?',
            ta: '${m.label} நீக்கவா?',
            hi: '${m.label} हटाएं?',
            kn: '${m.label} ತೆಗೆದುಹಾಕಬೇಕೇ?',
            te: '${m.label} తొలగించాలా?',
            ml: '${m.label} നീക്കം ചെയ്യണോ?')),
        content: Text(pickLang(lang,
            en: 'Its reminder will stop ringing.',
            ta: 'இதன் நினைவூட்டல் இனி ஒலிக்காது.',
            hi: 'इसका रिमाइंडर अब नहीं बजेगा।',
            kn: 'ಇದರ ಜ್ಞಾಪನೆ ಇನ್ನು ರಿಂಗ್ ಆಗುವುದಿಲ್ಲ.',
            te: 'దీని రిమైండర్ ఇక మోగదు.',
            ml: 'ഇതിന്റെ ഓർമ്മപ്പെടുത്തൽ ഇനി മുഴങ്ങില്ല.')),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text(pickLang(lang, en: 'Keep', ta: 'வைத்திரு', hi: 'रहने दें', kn: 'ಇರಲಿ', te: 'ఉంచండి', ml: 'നിലനിർത്തുക')),
          ),
          FilledButton(
            key: const Key('med_remove_yes'),
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(pickLang(lang, en: 'Remove', ta: 'நீக்கு', hi: 'हटाएं', kn: 'ತೆಗೆದುಹಾಕಿ', te: 'తొలగించండి', ml: 'നീക്കം ചെയ്യുക')),
          ),
        ],
      ),
    );
    if (yes != true) return;
    await (widget.remove ?? MedBridge.remove)(m.id);
    await _reload();
  }

  @override
  Widget build(BuildContext context) {
    final lang = appLanguage.value;
    final items = _items;
    return SaarthiScaffold(
      appBar: AppBar(
        title: Text(pickLang(lang, en: 'My medicines', ta: 'என் மருந்துகள்', hi: 'मेरी दवाएं', kn: 'ನನ್ನ ಔಷಧಿಗಳು', te: 'నా మందులు', ml: 'എന്റെ മരുന്നുകൾ')),
      ),
      floatingActionButton: FloatingActionButton.extended(
        key: const Key('medicines_add'),
        onPressed: () => _add(lang),
        icon: const Icon(Icons.add),
        label: Text(pickLang(lang, en: 'Add medicine', ta: 'மருந்து சேர்', hi: 'दवा जोड़ें', kn: 'ಔಷಧಿ ಸೇರಿಸಿ', te: 'మందు చేర్చండి', ml: 'മരുന്ന് ചേർക്കുക')),
      ),
      body: switch (items) {
        null => const Center(child: CircularProgressIndicator()),
        [] => Center(
            child: Padding(
              padding: const EdgeInsets.all(SaarthiSpace.xl),
              child: Text(
                pickLang(lang,
                    en: 'No medicines yet. Tap "Add medicine" to add one.',
                    ta: 'இன்னும் மருந்துகள் இல்லை. சேர்க்க "மருந்து சேர்" அழுத்தவும்.',
                    hi: 'अभी कोई दवा नहीं। जोड़ने के लिए "दवा जोड़ें" दबाएं।',
                    kn: 'ಇನ್ನೂ ಔಷಧಿಗಳಿಲ್ಲ. ಸೇರಿಸಲು "ಔಷಧಿ ಸೇರಿಸಿ" ಒತ್ತಿ.',
                    te: 'ఇంకా మందులు లేవు. చేర్చడానికి "మందు చేర్చండి" నొక్కండి.',
                    ml: 'ഇതുവരെ മരുന്നുകളില്ല. ചേർക്കാൻ "മരുന്ന് ചേർക്കുക" അമർത്തൂ.'),
                style: Theme.of(context).textTheme.titleMedium,
                textAlign: TextAlign.center,
              ),
            ),
          ),
        final list => ListView.separated(
            padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.lg, SaarthiSpace.lg, 96),
            itemCount: list.length,
            separatorBuilder: (_, __) => const SizedBox(height: SaarthiSpace.md),
            itemBuilder: (_, i) => _MedCard(med: list[i], lang: lang, onRemove: () => _remove(lang, list[i])),
          ),
      },
    );
  }
}

class _MedCard extends StatelessWidget {
  const _MedCard({required this.med, required this.lang, required this.onRemove});

  final MedReminderInfo med;
  final AppLanguage lang;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final times = ([...med.times]..sort()).join(', ');
    final byFamily = med.source == 'family';
    return DecoratedBox(
      key: Key('med_card_${med.id}'),
      decoration: softCard(SaarthiPalette.of(context)),
      child: Padding(
        padding: const EdgeInsets.all(SaarthiSpace.lg),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const IconBadge(icon: Icons.medication_outlined, size: 52),
            const SizedBox(width: SaarthiSpace.md),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(med.label, style: text.titleLarge),
                  const SizedBox(height: SaarthiSpace.xs),
                  Text(times.isEmpty ? '-' : times, style: text.titleMedium),
                  Text(medPurposeLabel(lang, med.purpose), style: text.bodyLarge),
                  const SizedBox(height: SaarthiSpace.xs),
                  Text(
                    byFamily
                        ? pickLang(lang, en: 'Added by family', ta: 'குடும்பம் சேர்த்தது', hi: 'परिवार ने जोड़ा', kn: 'ಕುಟುಂಬ ಸೇರಿಸಿದ್ದು', te: 'కుటుంబం చేర్చింది', ml: 'കുടുംബം ചേർത്തത്')
                        : pickLang(lang, en: 'Added by you', ta: 'நீங்கள் சேர்த்தது', hi: 'आपने जोड़ा', kn: 'ನೀವು ಸೇರಿಸಿದ್ದು', te: 'మీరు చేర్చింది', ml: 'നിങ്ങൾ ചേർത്തത്'),
                    style: text.bodyMedium,
                  ),
                  if (!med.active)
                    Text(
                      pickLang(lang, en: 'Paused', ta: 'நிறுத்தப்பட்டது', hi: 'रुका हुआ', kn: 'ವಿರಾಮದಲ್ಲಿದೆ', te: 'ఆపబడింది', ml: 'നിർത്തിവച്ചു'),
                      style: text.bodyMedium,
                    ),
                ],
              ),
            ),
            IconButton(
              key: Key('med_card_remove_${med.id}'),
              iconSize: 28,
              constraints: const BoxConstraints(minWidth: SaarthiSize.minTarget, minHeight: SaarthiSize.minTarget),
              icon: const Icon(Icons.delete_outline),
              tooltip: pickLang(lang, en: 'Remove', ta: 'நீக்கு', hi: 'हटाएं', kn: 'ತೆಗೆದುಹಾಕಿ', te: 'తొలగించండి', ml: 'നീക്കം ചെയ്യുക'),
              onPressed: onRemove,
            ),
          ],
        ),
      ),
    );
  }
}
