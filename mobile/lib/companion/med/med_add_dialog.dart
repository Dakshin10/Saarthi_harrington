import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import 'med_bridge.dart';

/// What the add-medicine form returns. [time] is "HH:MM", 24-hour.
class MedDraft {
  const MedDraft({required this.label, required this.time, this.purpose});

  final String label;
  final String time;
  final String? purpose;
}

/// Purposes the phone understands (native Purpose.wire). Labels: TA/HI NEED NATIVE REVIEW.
const List<String> medPurposes = ['bp', 'sugar', 'thyroid', 'heart', 'pain', 'other'];

String medPurposeLabel(AppLanguage lang, String? wire) => switch (wire) {
      'bp' => pickLang(lang, en: 'Blood pressure', ta: 'இரத்த அழுத்தம்', hi: 'ब्लड प्रेशर', kn: 'ಬಿಪಿ', te: 'బీపీ', ml: 'ബിപി'),
      'sugar' => pickLang(lang, en: 'Sugar', ta: 'சர்க்கரை', hi: 'शुगर', kn: 'ಶುಗರ್', te: 'షుగర్', ml: 'ഷുഗർ'),
      'thyroid' => pickLang(lang, en: 'Thyroid', ta: 'தைராய்டு', hi: 'थायरॉइड', kn: 'ಥೈರಾಯ್ಡ್', te: 'థైరాయిడ్', ml: 'തൈറോയ്ഡ്'),
      'heart' => pickLang(lang, en: 'Heart', ta: 'இதயம்', hi: 'दिल', kn: 'ಹೃದಯ', te: 'గుండె', ml: 'ഹൃദയം'),
      'pain' => pickLang(lang, en: 'Pain', ta: 'வலி', hi: 'दर्द', kn: 'ನೋವು', te: 'నొప్పి', ml: 'വേദന'),
      'other' => pickLang(lang, en: 'Other', ta: 'மற்றவை', hi: 'अन्य', kn: 'ಇತರೆ', te: 'ఇతర', ml: 'മറ്റുള്ളവ'),
      _ => pickLang(lang, en: 'Not set', ta: 'சொல்லவில்லை', hi: 'नहीं बताया', kn: 'ಹೇಳಿಲ್ಲ', te: 'చెప్పలేదు', ml: 'പറഞ്ഞിട്ടില്ല'),
    };

String _two(int n) => n.toString().padLeft(2, '0');

/// Family or senior adds a medicine: a short label as written on the strip, what it is for,
/// and the time. Saved on the phone; while family sharing is on, the name, times and purpose
/// also appear in the family's medicine list (see MedListReporter).
Future<MedDraft?> showAddMedicineDialog(BuildContext context, AppLanguage lang) =>
    showDialog<MedDraft>(context: context, builder: (_) => _AddMedicineDialog(lang: lang));

class _AddMedicineDialog extends StatefulWidget {
  const _AddMedicineDialog({required this.lang});

  final AppLanguage lang;

  @override
  State<_AddMedicineDialog> createState() => _AddMedicineDialogState();
}

class _AddMedicineDialogState extends State<_AddMedicineDialog> {
  final TextEditingController _label = TextEditingController();
  String? _purpose;
  TimeOfDay _time = const TimeOfDay(hour: 8, minute: 0);

  @override
  void dispose() {
    _label.dispose();
    super.dispose();
  }

  String get _hhmm => '${_two(_time.hour)}:${_two(_time.minute)}';

  @override
  Widget build(BuildContext context) {
    final lang = widget.lang;
    final ok = _label.text.trim().isNotEmpty;
    return AlertDialog(
      key: const Key('med_add_dialog'),
      title: Text(pickLang(lang, en: 'Add medicine', ta: 'மருந்து சேர்', hi: 'दवा जोड़ें', kn: 'ಔಷಧಿ ಸೇರಿಸಿ', te: 'మందు చేర్చండి', ml: 'മരുന്ന് ചേർക്കുക')),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextField(
              key: const Key('med_add_label'),
              controller: _label,
              maxLength: 40,
              decoration: InputDecoration(
                labelText: pickLang(lang, en: 'Name or look (e.g. small white tablet)', ta: 'பெயர் அல்லது அடையாளம் (எ.கா. சிறிய வெள்ளை மாத்திரை)', hi: 'नाम या पहचान (जैसे छोटी सफ़ेद गोली)', kn: 'ಹೆಸರು ಅಥವಾ ಗುರುತು (ಉದಾ. ಚಿಕ್ಕ ಬಿಳಿ ಮಾತ್ರೆ)', te: 'పేరు లేదా గుర్తు (ఉదా. చిన్న తెల్ల మాత్ర)', ml: 'പേര് അല്ലെങ്കിൽ അടയാളം (ഉദാ. ചെറിയ വെള്ള ഗുളിക)'),
              ),
              onChanged: (_) => setState(() {}),
            ),
            DropdownButtonFormField<String?>(
              key: const Key('med_add_purpose'),
              initialValue: _purpose,
              decoration: InputDecoration(labelText: pickLang(lang, en: 'What it is for', ta: 'எதற்கு', hi: 'किस लिए', kn: 'ಯಾವುದಕ್ಕಾಗಿ', te: 'దేనికోసం', ml: 'എന്തിനുള്ളത്')),
              items: [
                DropdownMenuItem<String?>(value: null, child: Text(medPurposeLabel(lang, null))),
                for (final p in medPurposes) DropdownMenuItem<String?>(value: p, child: Text(medPurposeLabel(lang, p))),
              ],
              onChanged: (v) => setState(() => _purpose = v),
            ),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              key: const Key('med_add_time'),
              icon: const Icon(Icons.schedule),
              label: Text(_hhmm, style: const TextStyle(fontSize: 22)),
              onPressed: () async {
                final picked = await showTimePicker(context: context, initialTime: _time);
                if (picked != null) setState(() => _time = picked);
              },
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          key: const Key('med_add_cancel'),
          onPressed: () => Navigator.of(context).pop(),
          child: Text(pickLang(lang, en: 'Cancel', ta: 'ரத்து', hi: 'रद्द करें', kn: 'ರದ್ದುಮಾಡಿ', te: 'రద్దు చేయండి', ml: 'റദ്ദാക്കുക')),
        ),
        FilledButton(
          key: const Key('med_add_save'),
          onPressed: ok ? () => Navigator.of(context).pop(MedDraft(label: _label.text.trim(), time: _hhmm, purpose: _purpose)) : null,
          child: Text(pickLang(lang, en: 'Save', ta: 'சேமி', hi: 'सेव करें', kn: 'ಉಳಿಸಿ', te: 'సేవ్ చేయండి', ml: 'സേവ് ചെയ്യുക')),
        ),
      ],
    );
  }
}

/// Add-medicine flow shared by the Medicines tab and Settings: the form, the save on the phone,
/// and (once saved) the "Alarms & reminders" ask. Returns true when a reminder was saved.
Future<bool> addMedicineReminder(BuildContext context, AppLanguage lang) async {
  final draft = await showAddMedicineDialog(context, lang);
  if (draft == null || !context.mounted) return false;
  final id = await MedBridge.upsert(label: draft.label, times: [draft.time], purpose: draft.purpose);
  if (!context.mounted) return id != null;
  if (id == null) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(pickLang(lang,
          en: 'Could not save. Use a short name without numbers like PAN or phone.',
          ta: 'சேமிக்க முடியவில்லை. எண்கள் இல்லாத சிறிய பெயர் கொடுங்கள்.',
          hi: 'सेव नहीं हुआ। बिना नंबर का छोटा नाम दें।',
          kn: 'ಉಳಿಸಲು ಆಗಲಿಲ್ಲ. ಸಂಖ್ಯೆ ಇಲ್ಲದ ಚಿಕ್ಕ ಹೆಸರು ಕೊಡಿ.',
          te: 'సేవ్ కాలేదు. అంకెలు లేని చిన్న పేరు ఇవ్వండి.',
          ml: 'സേവ് ചെയ്യാനായില്ല. അക്കങ്ങളില്ലാത്ത ചെറിയ പേര് നൽകൂ.')),
    ));
    return false;
  }
  await _askExactAlarmsIfNeeded(context, lang);
  return true;
}

/// Without "Alarms & reminders" Android may ring a medicine reminder up to an hour late
/// (real-user test 2026-12-11). Asks once per saved medicine; the switch is the user's.
Future<void> _askExactAlarmsIfNeeded(BuildContext context, AppLanguage lang) async {
  if (await MedBridge.exactAlarmsAllowed() || !context.mounted) return;
  final open = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(pickLang(lang, en: 'Ring on time?', ta: 'சரியான நேரத்தில் ஒலிக்கவா?', hi: 'सही समय पर बजे?', kn: 'ಸರಿಯಾದ ಸಮಯಕ್ಕೆ ರಿಂಗ್ ಆಗಬೇಕೇ?', te: 'సరైన సమయానికి మోగాలా?', ml: 'കൃത്യസമയത്ത് മുഴങ്ങണോ?')),
      content: Text(pickLang(lang,
          en: 'Turn on "Alarms & reminders" for Saarthi so the medicine reminder rings on the minute.',
          ta: 'மருந்து நினைவூட்டல் சரியான நிமிடத்தில் ஒலிக்க, Saarthi-க்கு "Alarms & reminders" இயக்கவும்.',
          hi: 'दवा का रिमाइंडर ठीक समय पर बजे, इसके लिए Saarthi के लिए "Alarms & reminders" चालू करें।',
          kn: 'ಔಷಧಿ ಜ್ಞಾಪನೆ ಸರಿಯಾದ ನಿಮಿಷಕ್ಕೆ ರಿಂಗ್ ಆಗಲು, Saarthi ಗಾಗಿ "Alarms & reminders" ಆನ್ ಮಾಡಿ.',
          te: 'మందు రిమైండర్ సరిగ్గా సమయానికి మోగాలంటే, Saarthi కోసం "Alarms & reminders" ఆన్ చేయండి.',
          ml: 'മരുന്ന് ഓർമ്മപ്പെടുത്തൽ കൃത്യസമയത്ത് മുഴങ്ങാൻ, Saarthi-ക്കായി "Alarms & reminders" ഓൺ ചെയ്യൂ.')),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(ctx, false),
          child: Text(pickLang(lang, en: 'Not now', ta: 'இப்போது இல்லை', hi: 'अभी नहीं', kn: 'ಈಗ ಬೇಡ', te: 'ఇప్పుడు వద్దు', ml: 'ഇപ്പോൾ വേണ്ട')),
        ),
        FilledButton(
          onPressed: () => Navigator.pop(ctx, true),
          child: Text(pickLang(lang, en: 'Open setting', ta: 'அமைப்பைத் திற', hi: 'सेटिंग खोलें', kn: 'ಸೆಟ್ಟಿಂಗ್ ತೆರೆಯಿರಿ', te: 'సెట్టింగ్ తెరవండి', ml: 'സെറ്റിംഗ് തുറക്കുക')),
        ),
      ],
    ),
  );
  if (open == true) await MedBridge.askExactAlarms();
}
