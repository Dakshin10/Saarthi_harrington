import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_glass.dart';
import '../../core/saarthi_ui.dart';

/// The home screen widgets. The same fixed list as WidgetKind.kt: change both together.
/// kn / te / ml: NEEDS NATIVE REVIEW.
enum HomeWidget {
  talk('talk'),
  mode('mode'),
  shortcuts('shortcuts'),
  small('small');

  const HomeWidget(this.code);

  final String code;

  String title(AppLanguage lang) => switch (this) {
        talk => pickLang(lang,
            en: 'Tap to talk', ta: 'பேசத் தட்டவும்', hi: 'बोलने के लिए दबाएँ', kn: 'ಮಾತನಾಡಲು ಒತ್ತಿ', te: 'మాట్లాడటానికి నొక్కండి', ml: 'സംസാരിക്കാൻ ടാപ്പ് ചെയ്യൂ'),
        mode => pickLang(lang,
            en: 'Guide or Action', ta: 'வழிகாட்டு அல்லது ஆக்ஷன்', hi: 'गाइड या एक्शन', kn: 'ಗೈಡ್ ಅಥವಾ ಆಕ್ಷನ್', te: 'గైడ్ లేదా యాక్షన్', ml: 'ഗൈഡ് അല്ലെങ്കിൽ ആക്ഷൻ'),
        shortcuts => pickLang(lang,
            en: 'Shortcuts', ta: 'குறுக்குவழிகள்', hi: 'शॉर्टकट', kn: 'ಶಾರ್ಟ್‌ಕಟ್‌ಗಳು', te: 'షార్ట్‌కట్‌లు', ml: 'കുറുക്കുവഴികൾ'),
        small => pickLang(lang, en: 'Small', ta: 'சிறியது', hi: 'छोटा', kn: 'ಚಿಕ್ಕದು', te: 'చిన్నది', ml: 'ചെറുത്'),
      };

  String about(AppLanguage lang) => switch (this) {
        talk => pickLang(lang,
            en: 'Tap it and speak.',
            ta: 'தட்டிப் பேசுங்கள்.',
            hi: 'दबाएँ और बोलें।',
            kn: 'ಒತ್ತಿ ಮಾತನಾಡಿ.',
            te: 'నొక్కి మాట్లాడండి.',
            ml: 'ടാപ്പ് ചെയ്ത് സംസാരിക്കൂ.'),
        mode => pickLang(lang,
            en: 'Choose if Saarthi shows you how or does it for you.',
            ta: 'சாரதி வழி காட்டுவதா, உங்களுக்காகச் செய்வதா என்று தேர்ந்தெடுங்கள்.',
            hi: 'चुनें कि सारथी तरीका दिखाए या आपके लिए काम करे।',
            kn: 'ಸಾರಥಿ ದಾರಿ ತೋರಿಸಬೇಕೇ ಅಥವಾ ನಿಮಗಾಗಿ ಮಾಡಬೇಕೇ ಎಂದು ಆರಿಸಿ.',
            te: 'సారథి దారి చూపాలా లేదా మీ కోసం చేయాలా ఎంచుకోండి.',
            ml: 'സാരഥി വഴി കാണിക്കണോ നിങ്ങൾക്കായി ചെയ്യണോ എന്ന് തിരഞ്ഞെടുക്കൂ.'),
        shortcuts => pickLang(lang,
            en: 'Open an app, message, call or add an event.',
            ta: 'ஆப் திறக்க, செய்தி அனுப்ப, அழைக்க, நிகழ்வு சேர்க்க.',
            hi: 'ऐप खोलें, संदेश भेजें, कॉल करें या इवेंट जोड़ें।',
            kn: 'ಆ್ಯಪ್ ತೆರೆಯಿರಿ, ಸಂದೇಶ, ಕರೆ ಅಥವಾ ಈವೆಂಟ್ ಸೇರಿಸಿ.',
            te: 'యాప్ తెరవండి, సందేశం, కాల్ లేదా ఈవెంట్ చేర్చండి.',
            ml: 'ആപ്പ് തുറക്കുക, സന്ദേശം, കോൾ, ഇവന്റ് ചേർക്കുക.'),
        small => pickLang(lang,
            en: 'A small button to talk to Saarthi.',
            ta: 'சாரதியுடன் பேச ஒரு சிறிய பொத்தான்.',
            hi: 'सारथी से बात करने का छोटा बटन।',
            kn: 'ಸಾರಥಿಯೊಂದಿಗೆ ಮಾತನಾಡಲು ಚಿಕ್ಕ ಬಟನ್.',
            te: 'సారథితో మాట్లాడటానికి చిన్న బటన్.',
            ml: 'സാരഥിയോട് സംസാരിക്കാൻ ഒരു ചെറിയ ബട്ടൺ.'),
      };
}

String _pageTitle(AppLanguage lang) => pickLang(lang,
    en: 'Home screen widgets',
    ta: 'முகப்புத் திரை விட்ஜெட்டுகள்',
    hi: 'होम स्क्रीन विजेट',
    kn: 'ಹೋಮ್ ಸ್ಕ್ರೀನ್ ವಿಜೆಟ್‌ಗಳು',
    te: 'హోమ్ స్క్రీన్ విడ్జెట్‌లు',
    ml: 'ഹോം സ്ക്രീൻ വിജറ്റുകൾ');

String _pageAbout(AppLanguage lang) => pickLang(lang,
    en: 'Choose one to put on your home screen.',
    ta: 'முகப்புத் திரையில் வைக்க ஒன்றைத் தேர்ந்தெடுங்கள்.',
    hi: 'होम स्क्रीन पर रखने के लिए एक चुनें।',
    kn: 'ಹೋಮ್ ಸ್ಕ್ರೀನ್‌ನಲ್ಲಿ ಇಡಲು ಒಂದನ್ನು ಆರಿಸಿ.',
    te: 'హోమ్ స్క్రీన్‌పై ఉంచడానికి ఒకటి ఎంచుకోండి.',
    ml: 'ഹോം സ്ക്രീനിൽ വയ്ക്കാൻ ഒന്ന് തിരഞ്ഞെടുക്കൂ.');

/// Opens the widget list. Only the action build has widgets.
class HomeWidgetsSettingsTile extends StatelessWidget {
  const HomeWidgetsSettingsTile({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) => ValueListenableBuilder<bool>(
        valueListenable: ActionMode.available,
        builder: (context, available, _) => !available
            ? const SizedBox.shrink()
            : ListTile(
                key: const Key('settings_home_widgets'),
                leading: const Icon(Icons.widgets_outlined),
                title: Text(_pageTitle(lang)),
                subtitle: Text(_pageAbout(lang)),
                trailing: const Icon(Icons.chevron_right_rounded),
                onTap: () => unawaited(
                  Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => WidgetGalleryScreen(lang: lang))),
                ),
              ),
      );
}

/// Every widget as it will look, each with one button that asks the phone to add it.
class WidgetGalleryScreen extends StatefulWidget {
  const WidgetGalleryScreen({super.key, required this.lang});

  final AppLanguage lang;

  @override
  State<WidgetGalleryScreen> createState() => _WidgetGalleryScreenState();
}

class _WidgetGalleryScreenState extends State<WidgetGalleryScreen> {
  Map<String, Uint8List> _pictures = const {};

  @override
  void initState() {
    super.initState();
    SaarthiBridge.widgetPreviews().then((pictures) {
      if (mounted) setState(() => _pictures = pictures);
    });
  }

  Future<void> _add(HomeWidget widget) async {
    final asked = await SaarthiBridge.pinWidget(widget.code);
    if (asked || !mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(duration: const Duration(seconds: 10), content: Text(_byHand(this.widget.lang))));
  }

  static String _byHand(AppLanguage lang) => pickLang(lang,
      en: 'Your home screen does not allow this. Hold an empty place on it, tap Widgets, then Saarthi.',
      ta: 'உங்கள் முகப்புத் திரை இதை அனுமதிக்கவில்லை. காலியான இடத்தை அழுத்திப் பிடித்து, விட்ஜெட்டுகள், பிறகு Saarthi என்பதைத் தட்டுங்கள்.',
      hi: 'आपकी होम स्क्रीन इसकी अनुमति नहीं देती। खाली जगह दबाकर रखें, विजेट और फिर Saarthi दबाएँ।',
      kn: 'ನಿಮ್ಮ ಹೋಮ್ ಸ್ಕ್ರೀನ್ ಇದನ್ನು ಅನುಮತಿಸುವುದಿಲ್ಲ. ಖಾಲಿ ಜಾಗವನ್ನು ಒತ್ತಿ ಹಿಡಿದು, ವಿಜೆಟ್‌ಗಳು, ನಂತರ Saarthi ಒತ್ತಿ.',
      te: 'మీ హోమ్ స్క్రీన్ దీన్ని అనుమతించదు. ఖాళీ చోట నొక్కి పట్టుకుని, విడ్జెట్‌లు, తర్వాత Saarthi నొక్కండి.',
      ml: 'നിങ്ങളുടെ ഹോം സ്ക്രീൻ ഇത് അനുവദിക്കുന്നില്ല. ഒഴിഞ്ഞ സ്ഥലത്ത് അമർത്തിപ്പിടിച്ച്, വിജറ്റുകൾ, പിന്നെ Saarthi ടാപ്പ് ചെയ്യൂ.');

  @override
  Widget build(BuildContext context) {
    final lang = widget.lang;
    return SaarthiScaffold(
      appBar: AppBar(toolbarHeight: 76, title: const SaarthiWordmark(size: 28)),
      body: ListView(
        key: const Key('widget_gallery'),
        padding: const EdgeInsets.all(SaarthiSpace.lg),
        children: [
          SaarthiPageTitle(title: _pageTitle(lang), subtitle: _pageAbout(lang)),
          for (final w in HomeWidget.values)
            Padding(
              padding: const EdgeInsets.only(top: SaarthiSpace.lg),
              child: _WidgetCard(lang: lang, widget: w, picture: _pictures[w.code], onAdd: () => _add(w)),
            ),
        ],
      ),
    );
  }
}

class _WidgetCard extends StatelessWidget {
  const _WidgetCard({required this.lang, required this.widget, required this.picture, required this.onAdd});

  final AppLanguage lang;
  final HomeWidget widget;
  final Uint8List? picture;
  final VoidCallback onAdd;

  static const double _oneRow = 88;
  static const double _twoRows = 176;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final title = widget.title(lang);
    final add = pickLang(lang,
        en: 'Add to home screen',
        ta: 'முகப்புத் திரையில் சேர்',
        hi: 'होम स्क्रीन पर जोड़ें',
        kn: 'ಹೋಮ್ ಸ್ಕ್ರೀನ್‌ಗೆ ಸೇರಿಸಿ',
        te: 'హోమ్ స్క్రీన్‌కు చేర్చండి',
        ml: 'ഹോം സ്ക്രീനിൽ ചേർക്കൂ');
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(SaarthiSpace.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SizedBox(
              height: widget == HomeWidget.talk || widget == HomeWidget.mode ? _oneRow : _twoRows,
              child: picture == null
                  ? null
                  : Image.memory(picture!, fit: BoxFit.contain, gaplessPlayback: true, excludeFromSemantics: true),
            ),
            const SizedBox(height: SaarthiSpace.md),
            Text(title, style: Theme.of(context).textTheme.titleMedium),
            Text(widget.about(lang), style: TextStyle(fontSize: SaarthiType.body, color: p.inkMuted)),
            const SizedBox(height: SaarthiSpace.md),
            Semantics(
              container: true,
              label: '$add: $title',
              button: true,
              excludeSemantics: true,
              onTap: onAdd,
              child: FilledButton.icon(
                key: Key('add_widget_${widget.code}'),
                onPressed: onAdd,
                icon: const Icon(Icons.add_rounded),
                label: Text(add),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
