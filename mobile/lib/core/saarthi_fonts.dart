/// Bundled fonts (U3). Families are registered in pubspec.yaml; the Kotlin overlay loads the same
/// files from flutter_assets (overlay/SaarthiFonts.kt). Add a family here when a language is added.
class SaarthiFonts {
  static const latin = 'NotoSans';
  static const tamil = 'NotoSansTamil';
  static const devanagari = 'NotoSansDevanagari';
  static const kannada = 'NotoSansKannada';
  static const telugu = 'NotoSansTelugu';
  static const malayalam = 'NotoSansMalayalam';

  /// The phone's own serif (Noto Serif), for the Saarthi name on the home screen. Indian scripts
  /// have no serif here and use [serifFallback].
  static const serif = 'serif';
  static const serifFallback = [latin, ...fallback];

  /// Per-glyph fallback after [latin]: mixed text like "WhatsApp-ல் message" shapes each run
  /// with the right script font.
  static const fallback = [tamil, devanagari, kannada, telugu, malayalam];

  /// Asset paths per family (Regular, Bold), used by tests and documentation.
  static const assets = {
    latin: ['assets/fonts/NotoSans-Regular.ttf', 'assets/fonts/NotoSans-Bold.ttf'],
    tamil: ['assets/fonts/NotoSansTamil-Regular.ttf', 'assets/fonts/NotoSansTamil-Bold.ttf'],
    devanagari: [
      'assets/fonts/NotoSansDevanagari-Regular.ttf',
      'assets/fonts/NotoSansDevanagari-Bold.ttf',
    ],
    kannada: ['assets/fonts/NotoSansKannada-Regular.ttf', 'assets/fonts/NotoSansKannada-Bold.ttf'],
    telugu: ['assets/fonts/NotoSansTelugu-Regular.ttf', 'assets/fonts/NotoSansTelugu-Bold.ttf'],
    malayalam: ['assets/fonts/NotoSansMalayalam-Regular.ttf', 'assets/fonts/NotoSansMalayalam-Bold.ttf'],
  };
}
