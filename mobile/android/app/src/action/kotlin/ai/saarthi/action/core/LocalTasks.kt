package ai.saarthi.action.core

import java.math.BigDecimal
import java.math.MathContext
import java.text.Normalizer

/** A request the phone can carry out by itself, without a server or a model. */
sealed interface LocalTask {
    /** Shows a page of the phone's Settings. */
    data class ShowPage(val topic: SettingTopic) : LocalTask

    data class Switch(val topic: SettingTopic, val on: Boolean) : LocalTask

    data class TextSize(val bigger: Boolean) : LocalTask

    data class Brightness(val up: Boolean) : LocalTask

    data class RingVolume(val up: Boolean) : LocalTask

    data class Torch(val on: Boolean) : LocalTask

    data class Alarm(val hour: Int, val minute: Int) : LocalTask

    /** The alarm was asked for without a time, or without saying morning or evening. */
    data class AlarmDetail(val missing: Missing) : LocalTask {
        enum class Missing { TIME, HALF_OF_DAY }
    }

    /** [keys] starts with C and ends with =. */
    data class Sum(val keys: List<String>) : LocalTask
}

/** One page or switch of the phone's Settings, and the names it goes by. */
enum class SettingTopic(
    val title: String,
    /** Tried in this order: not every phone has every page. */
    val pages: List<String>,
    val said: List<String>,
    /** What the page or the row is called on the screen, in lower case. */
    val labels: Set<String>,
    val packages: Set<String> = setOf(SETTINGS_APP),
    val hasSwitch: Boolean = true,
    /** For a page without a title: texts that only this page shows together. */
    val untitled: Set<String> = emptySet(),
) {
    BATTERY_SAVER(
        "Battery saver", listOf("android.settings.BATTERY_SAVER_SETTINGS"),
        listOf(
            "battery saver", "power saving mode", "power saving", "power saver", "பேட்டரி சேவர்", "பேட்டரி சேவரை",
            "बैटरी सेवर", "బ్యాటరీ సేవర్", "ಬ್ಯಾಟರಿ ಸೇವರ್", "ബാറ്ററി സേവർ",
        ),
        setOf("battery saver", "use battery saver", "power saving", "power saving mode", "low-power mode"),
    ),
    WIFI(
        "Wi-Fi", listOf("android.settings.WIFI_SETTINGS"),
        listOf(
            "wifi", "wi fi", "wlan", "வைஃபை", "வைஃபையை", "வைபை", "வைபையை", "वाईफाई", "वाई फाई", "वायफाय", "वाइफाइ",
            "ವೈಫೈ", "ವೈ ಫೈ", "వైఫై", "వై ఫై", "വൈഫൈ", "വൈ ഫൈ",
        ),
        setOf("wi-fi", "wi‑fi", "wifi", "wlan", "use wi-fi", "வைஃபை", "वाई-फ़ाई", "ವೈ-ಫೈ", "వై-ఫై", "വൈഫൈ"),
    ),
    BLUETOOTH(
        "Bluetooth", listOf("android.settings.BLUETOOTH_SETTINGS"),
        listOf(
            "bluetooth", "blue tooth", "ப்ளூடூத்", "ப்ளூடூத்தை", "புளூடூத்", "புளூடூத்தை", "புளூடூத்து", "ब्लूटूथ",
            "ब्लू टूथ", "ಬ್ಲೂಟೂತ್", "ಬ್ಲೂಟೂತ್ ಅನ್ನು", "బ్లూటూత్", "బ్లూటూత్ని", "బ్లూటూత్ను", "ബ്ലൂടൂത്ത്", "ബ്ലൂടൂത്",
        ),
        setOf("bluetooth", "use bluetooth", "புளூடூத்", "ब्लूटूथ", "ಬ್ಲೂಟೂತ್", "బ్లూటూత్", "ബ്ലൂടൂത്ത്"),
    ),
    LOCATION(
        "Location", listOf("android.settings.LOCATION_SOURCE_SETTINGS"),
        listOf(
            "location", "gps", "லொகேஷன்", "லொகேஷனை", "இருப்பிடம்", "இருப்பிடத்தை", "लोकेशन", "जीपीएस", "ಲೊಕೇಶನ್",
            "లొకేషన్", "ലൊക്കേഷൻ",
        ),
        setOf("location", "use location", "location access", "இருப்பிடம்", "लोकेशन", "जगह", "ಸ್ಥಳ", "లొకేషన్", "ലൊക്കേഷൻ"),
    ),
    DO_NOT_DISTURB(
        "Do not disturb", listOf("android.settings.ZEN_MODE_SETTINGS", "android.settings.SOUND_SETTINGS"),
        listOf(
            "do not disturb", "do not disturb mode", "dont disturb", "don't disturb", "dnd", "டு நாட் டிஸ்டர்ப்",
            "தொந்தரவு செய்ய வேண்டாம்", "डू नॉट डिस्टर्ब", "परेशान न करें", "డు నాట్ డిస్టర్బ్", "ಡು ನಾಟ್ ಡಿಸ್ಟರ್ಬ್",
            "ഡു നോട്ട് ഡിസ്റ്റർബ്",
        ),
        setOf("do not disturb", "use do not disturb", "தொந்தரவு செய்ய வேண்டாம்", "परेशान न करें", "అంతరాయం కలిగించవద్దు", "ಅಡಚಣೆ ಮಾಡಬೇಡಿ", "ശല്യപ്പെടുത്തരുത്"),
    ),
    AUTO_ROTATE(
        "Auto-rotate", listOf("android.settings.AUTO_ROTATE_SETTINGS", "android.settings.DISPLAY_SETTINGS"),
        listOf("auto rotate", "autorotate", "auto rotation", "screen rotation", "ஆட்டோ ரொட்டேட்", "ऑटो रोटेट"),
        setOf("auto-rotate screen", "use auto-rotate", "auto-rotate", "auto rotate"),
    ),
    STORAGE(
        "Storage", listOf("android.settings.INTERNAL_STORAGE_SETTINGS"),
        listOf("storage space", "storage", "ஸ்டோரேஜ்", "स्टोरेज", "స్టోరేజ్", "ಸ್ಟೋರೇಜ್", "സ്റ്റോറേജ്"),
        setOf("storage", "storage space", "internal storage", "manage storage"),
        setOf(SETTINGS_APP, "com.sec.android.app.myfiles", "com.miui.securitycenter"), hasSwitch = false,
    ),
    BATTERY(
        "Battery", listOf("android.intent.action.POWER_USAGE_SUMMARY"),
        listOf("battery", "பேட்டரி", "बैटरी", "బ్యాటరీ", "ಬ್ಯಾಟರಿ", "ബാറ്ററി"),
        setOf("battery", "battery usage"),
        setOf(SETTINGS_APP, "com.miui.securitycenter", "com.samsung.android.lool"), hasSwitch = false,
    ),
    DISPLAY(
        "Display", listOf("android.settings.DISPLAY_SETTINGS"), listOf("display", "டிஸ்ப்ளே", "डिस्प्ले", "డిస్‌ప్లే", "ಡಿಸ್‌ಪ್ಲೇ", "ഡിസ്പ്ലേ"),
        setOf("display", "display & brightness", "display and brightness"), hasSwitch = false,
    ),
    SOUND(
        "Sound", listOf("android.settings.SOUND_SETTINGS"), listOf("sound and vibration", "sound", "சவுண்ட்", "साउंड", "సౌండ్", "ಸೌಂಡ್", "സൗണ്ട്"),
        setOf("sound", "sound & vibration", "sounds and vibration", "sounds & vibration", "sound and vibration"), hasSwitch = false,
    ),
    ACCESSIBILITY(
        "Accessibility", listOf("android.settings.ACCESSIBILITY_SETTINGS"), listOf("accessibility"),
        setOf("accessibility"), hasSwitch = false, untitled = setOf("vision", "hearing", "accessibility menu", "downloaded apps"),
    ),
    DATE_TIME(
        "Date and time", listOf("android.settings.DATE_SETTINGS"), listOf("date and time"),
        setOf("date & time", "date and time"), hasSwitch = false,
    ),
    ABOUT_PHONE(
        "About phone", listOf("android.settings.DEVICE_INFO_SETTINGS"), listOf("about phone"), setOf("about phone"), hasSwitch = false,
    ),
}

const val SETTINGS_APP = "com.android.settings"

/**
 * What a request asks for, or null when the phone does not know every word of it. "Turn off
 * Bluetooth for my speaker and call Ravi" is left to the server: half a request is never done in
 * silence. The language is not needed: people mix them.
 *
 * NEEDS NATIVE REVIEW: every word list except English.
 */
object LocalTasks {
    fun match(goal: String): LocalTask? {
        val text = splitVerb(norm(goal))
        if (text.isEmpty()) return null
        return torch(text) ?: sum(goal) ?: alarm(goal) ?: textSize(text) ?: brightness(text) ?: ringVolume(text) ?: setting(text)
    }

    // --- words ----------------------------------------------------------------------------

    /** Lower case, without hyphens, joiners and the Hindi dot: "Wi-Fi" is "wifi", "वाई-फ़ाई" is "वाईफाई". */
    internal fun norm(text: String): String {
        val open = Normalizer.normalize(text.lowercase().replace('’', '\''), Normalizer.Form.NFD)
        val bare = Normalizer.normalize(open.replace(DROPPED, ""), Normalizer.Form.NFC)
        return bare.replace("&", " and ").replace(PUNCTUATION, " ").trim().replace(SPACES, " ")
    }

    private val DROPPED = Regex("[\u093c\u200c\u200d-]")
    private val PUNCTUATION = Regex("[.,!?।]")
    private val SPACES = Regex("\\s+")

    private fun words(vararg lines: String): Set<String> = lines.flatMap { norm(it).split(' ') }.filter { it.isNotEmpty() }.toSet()

    private fun phrases(vararg all: String): List<String> = all.map(::norm).sortedByDescending { it.length }

    /** [text] without the longest of these phrases it holds as whole words; null when it holds none. */
    private fun cut(text: String, phrases: List<String>): String? {
        val padded = " $text "
        val found = phrases.firstOrNull { " $it " in padded } ?: return null
        return padded.replaceFirst(" $found ", " ").trim()
    }

    private fun only(text: String, allowed: Set<String>): Boolean = text.split(' ').all { it.isEmpty() || it in allowed }

    /** "turn wifi off" and "switch the bluetooth on": the verb stands apart from on and off. */
    private fun splitVerb(text: String): String =
        Regex("^((?:please |can you |could you )*)(?:turn|switch|put) (?!on |off )(.+) (on|off)( please| now)?$").replace(text, "$1turn $3 $2")

    private val ON = phrases(
        "turn on", "switch on", "put on", "enable", "start", "on", "ஆன்", "இயக்கு", "போடு", "போடுங்க", "போடுங்கள்", "चालू", "ऑन",
        "जलाओ", "जला", "chalu", "ಆನ್", "ఆన్", "ഓൺ", "ഓണാക്കൂ", "ഓണാക്കുക",
    )
    private val OFF = phrases(
        "turn off", "switch off", "shut off", "put off", "disable", "stop", "off", "ஆஃப்", "ஆப்", "அணை", "அணைக்கவும்", "நிறுத்து",
        "बंद", "बन्द", "ऑफ", "band", "bandh", "ಆಫ್", "ఆఫ్", "ഓഫ്", "ഓഫാക്കൂ", "ഓഫാക്കുക",
    )

    /** Words that add nothing. Any other word that is left over means "not understood". */
    private val FILLER = words(
        "please kindly can could you my the a phone phones mobile mode now it to this in on of for me saarthi",
        "pannu pannunga pannungo pannidu seiyunga karo kar do kijiye dijiye mera ko",
        "செய் செய்யவும் செய்யுங்கள் செய்யுங்க பண்ணு பண்ணுங்க பண்ணுங்கள் என் எனது போன் ஃபோன் மொபைல் தயவுசெய்து",
        "करो कर करें कीजिए कीजिये दो दीजिए दे को मेरा मेरे फोन का की में मोबाइल कृपया",
        "ಮಾಡಿ ಮಾಡು ನನ್ನ ಫೋನ್ ಅನ್ನು ದಯವಿಟ್ಟು చేయి చేయండి చెయ్యి చెయ్యండి చేయి నా ఫోన్ ను ని దయచేసి",
        "ചെയ്യൂ ചെയ്യുക ആക്കൂ ആക്കുക എന്റെ ഫോൺ ദയവായി",
    )
    private val SHOW_FILLER = FILLER + words(
        "open show check see settings setting page go take tell is are there what whats how much many free left remaining available full usage used your",
        "காட்டு காட்டுங்கள் காட்டுங்க திற திறக்கவும் எவ்வளவு இருக்கு இருக்கிறது பக்கம் அமைப்புகள்",
        "खोलो खोल खोलें दिखाओ दिखाइए कितना कितनी है बची खाली सेटिंग सेटिंग्स पेज",
        "తెరువు తెరవండి చూపించు చూపించండి ఎంత ఉంది పేజీ ತೆರೆ ತೆರೆಯಿರಿ ತೋರಿಸು ತೋರಿಸಿ ಎಷ್ಟು ಇದೆ ಪುಟ",
        "തുറക്കൂ തുറക്കുക കാണിക്കൂ കാണിക്കുക എത്ര ഉണ്ട് പേജ്",
    )

    // --- switches and pages ---------------------------------------------------------------

    private val TORCH = phrases(
        "torch light", "torchlight", "torch", "flash light", "flashlight", "டார்ச் லைட்", "டார்ச்லைட்", "டார்ச்", "டார்ச்சை",
        "टॉर्च", "टार्च", "फ्लैशलाइट", "ಟಾರ್ಚ್", "టార్చ్", "ടോർച്ച്",
    )
    private val SAID = SettingTopic.entries.associateWith { t -> phrases(*t.said.toTypedArray()) }

    private fun direction(text: String): Pair<Boolean, String>? =
        cut(text, OFF)?.let { false to it } ?: cut(text, ON)?.let { true to it }

    private fun torch(text: String): LocalTask? {
        val (on, left) = direction(cut(text, TORCH) ?: return null) ?: return null
        return LocalTask.Torch(on).takeIf { only(left, FILLER) }
    }

    private fun setting(text: String): LocalTask? {
        val (topic, rest) = SettingTopic.entries.firstNotNullOfOrNull { t -> cut(text, SAID.getValue(t))?.let { t to it } } ?: return null
        if (topic.hasSwitch) {
            direction(rest)?.let { (on, left) -> return LocalTask.Switch(topic, on).takeIf { only(left, FILLER) } }
        }
        return LocalTask.ShowPage(topic).takeIf { only(rest, SHOW_FILLER) }
    }

    // --- bigger, brighter, louder ---------------------------------------------------------

    private val MAKE = FILLER + words(
        "make text size sizes bit little screen all turn level up down",
        "konjam thoda அளவு அளவை கொஞ்சம் ஆக்கு ஆக்குங்க மாற்று साइज आकार थोडा बना बनाओ सब పరిమాణం కొంచెం ಗಾತ್ರ ಸ್ವಲ್ಪ വലുപ്പം അല്പം",
    )

    /** Every word is known, one side is named and the other is not. True for "more". */
    private fun more(text: String, about: Set<String>, up: Set<String>, down: Set<String>, also: Set<String> = emptySet()): Boolean? {
        val said = text.split(' ').toSet()
        val more = said.any { it in up }
        if (said.none { it in about } || more == said.any { it in down }) return null
        return more.takeIf { said.all { it in about || it in up || it in down || it in MAKE || it in also } }
    }

    private val TEXT = words(
        "text font fonts letters letter words writing ezhuthu akshar",
        "எழுத்து எழுத்தை எழுத்துக்கள் எழுத்துக்களை எழுத்துகளை ஃபாண்ட் டெக்ஸ்ட் अक्षर अक्षरों टेक्स्ट फॉन्ट फोंट",
        "అక్షరాలు అక్షరాలను అక్షరాల టెక్స్ట్ ఫాంట్ ಅಕ್ಷರ ಅಕ್ಷರಗಳು ಅಕ್ಷರಗಳನ್ನು ಪಠ್ಯ ಫಾಂಟ್ അക്ഷരം അക്ഷരങ്ങൾ ടെക്സ്റ്റ് ഫോണ്ട്",
    )
    private val BIGGER = words(
        "bigger larger increase enlarge big large perusu perusa bada bade",
        "பெரிதாக்கு பெரிதாக்குங்கள் பெரிதாக பெரிசா பெருசா பெருசாக்கு பெரிய बडा बडे बडी बढाओ",
        "పెద్దగా పెద్దవిగా పెద్దది పెంచు పెంచండి ದೊಡ್ಡದು ದೊಡ್ಡದಾಗಿ ದೊಡ್ಡದಾಗಿಸಿ ದೊಡ್ಡ ಹೆಚ್ಚಿಸಿ വലുതാക്കൂ വലുതാക്കുക വലുത് വലുതായി",
    )
    private val SMALLER = words(
        "smaller decrease reduce small chinnadha chota chote",
        "சிறிதாக்கு சிறிதாக்குங்கள் சிறிதாக சின்னதா சிறிய छोटा छोटे छोटी घटाओ",
        "చిన్నగా చిన్నవిగా చిన్నది తగ్గించు తగ్గించండి ಚಿಕ್ಕದು ಚಿಕ್ಕದಾಗಿ ಚಿಕ್ಕದಾಗಿಸಿ ಕಡಿಮೆ ചെറുതാക്കൂ ചെറുതാക്കുക ചെറുത് കുറയ്ക്കൂ",
    )

    private fun textSize(text: String): LocalTask? =
        more(text, TEXT, BIGGER, SMALLER, words("on"))?.let { LocalTask.TextSize(it) }

    private val BRIGHTNESS = words(
        "brightness velicham roshni பிரைட்னஸ் பிரைட்னஸை வெளிச்சம் வெளிச்சத்தை பிரகாசம் பிரகாசத்தை ब्राइटनेस रोशनी चमक",
        "బ్రైట్నెస్ వెలుగు ప్రకాశం ಬ್ರೈಟ್ನೆಸ್ ಬೆಳಕು ಪ್ರಕಾಶ ബ്രൈറ്റ്നസ് വെളിച്ചം",
    )
    private val SCREEN = words("screen display திரை திரையின் ஸ்கிரீன் स्क्रीन స్క్రీన్ ಪರದೆ ಸ್ಕ್ರೀನ್ സ്ക്രീൻ")
    private val MORE = words(
        "increase raise up higher more koottu koottunga adhigam badhao badha zyada",
        "அதிகரி அதிகரிக்கவும் அதிகமாக்கு அதிகம் கூட்டு கூட்டுங்கள் கூட்டுங்க ஏத்து बढाओ बढा बढाएं ज्यादा",
        "పెంచు పెంచండి ఎక్కువ ಹೆಚ್ಚಿಸಿ ಹೆಚ್ಚಿಸು ಹೆಚ್ಚು ಜಾಸ್ತಿ കൂട്ടൂ കൂട്ടുക കൂടുതൽ",
    )
    private val LESS = words(
        "decrease reduce lower down less kammi kurai kam ghatao",
        "குறை குறைக்கவும் குறையுங்கள் குறைங்க கம்மி कम घटाओ घटा घटाएं",
        "తగ్గించు తగ్గించండి తక్కువ ಕಡಿಮೆ ಇಳಿಸಿ കുറയ്ക്കൂ കുറയ്ക്കുക കുറച്ച്",
    )

    private fun brightness(text: String): LocalTask? {
        val up = more(text, BRIGHTNESS, MORE + "brighter", LESS + setOf("dimmer", "dim"), SCREEN)
        if (up != null) return LocalTask.Brightness(up)
        val way = more(text, SCREEN, setOf("brighter"), setOf("dimmer", "dim")) ?: return null
        // "The screen is dim" complains, "dim the screen" asks.
        val said = text.split(' ')
        if (!way && "dimmer" !in said && "make" !in said && said.first() != "dim") return null
        return LocalTask.Brightness(way)
    }

    private val RING = words(
        "ring ringing ringer ringtone ringtones ரிங்டோன் ரிங் ரிங்கிங் रिंगटोन रिंग రింగ్‌టోన్ రింగ్ ರಿಂಗ್‌ಟೋನ್ ರಿಂಗ್ റിംഗ്ടോൺ റിങ്ടോൺ റിംഗ്",
    )
    private val VOLUME = words(
        "sound volume tone level saththam satham awaaz சத்தம் சத்தத்தை வால்யூம் आवाज वॉल्यूम",
        "సౌండ్ శబ్దం వాల్యూమ్ ಸೌಂಡ್ ಶಬ್ದ ವಾಲ್ಯೂಮ್ ശബ്ദം വോള്യം",
    )

    private fun ringVolume(text: String): LocalTask? =
        more(text, RING, MORE + "louder", LESS + setOf("quieter", "softer"), VOLUME)?.let { LocalTask.RingVolume(it) }

    // --- alarm ----------------------------------------------------------------------------

    private val ALARM = phrases(
        "alarm", "alaram", "wake me up", "wake me", "அலாரம்", "அலாரத்தை", "अलार्म", "ಅಲಾರಂ", "ಅಲಾರಾಂ", "అలారం", "അലാറം",
    )
    private val MORNING = words("am morning early kaalai kalai subah காலை காலையில் सुबह सवेरे ఉదయం ಬೆಳಿಗ್ಗೆ ಬೆಳಗ್ಗೆ രാവിലെ")
    private val EVENING = words(
        "pm afternoon noon evening maalai mathiyam shaam dopahar மதியம் மாலை மாலையில் दोपहर शाम",
        "మధ్యాహ్నం సాయంత్రం ಮಧ್ಯಾಹ್ನ ಸಂಜೆ ഉച്ചയ്ക്ക് വൈകുന്നേരം വൈകീട്ട്",
    )
    private val NIGHT = words("night tonight iravu raat இரவு रात రాత్రి ರಾತ್ರಿ രാത്രി")
    private val ALARM_FILLER = FILLER + words(
        "set an create make put add new at up ring o'clock oclock tomorrow today",
        "vai vaiyunga vekka manikku mani naalai lagao laga baje kal",
        "வை வைக்கவும் வையுங்கள் வைங்க வைக்க செட் மணி மணிக்கு நாளை நாளைக்கு இன்று அடிக்க",
        "लगाओ लगा लगाएं लगाइए सेट बजे के लिए आज",
        "పెట్టు పెట్టండి గంటలకు గంటకు రేపు ಇಡಿ ಇಡು ಗಂಟೆಗೆ ನಾಳೆ വെക്കൂ വെക്കുക വയ്ക്കൂ വയ്ക്കുക മണിക്ക് നാളെ",
    )
    private val DOTTED_HALF = Regex("""\b([ap])\.\s?m\b\.?""")
    private val GLUED_HALF = Regex("""(\d)\s?([ap]m)\b""")
    // Android reads a bare colon at the edge of a set as "[:alpha:]" and refuses the pattern.
    private val CLOCK = Regex("""(?<![\d.\:])(\d{1,2})(?:[.\s\:](\d{2}))?(?![\d\:])""")

    private fun alarm(goal: String): LocalTask? {
        val plain = GLUED_HALF.replace(DOTTED_HALF.replace(goal.lowercase(), "$1m"), "$1 $2")
        val time = CLOCK.find(plain)
        val rest = cut(norm(if (time == null) plain else plain.removeRange(time.range)), ALARM) ?: return null
        val said = rest.split(' ').filter { it.isNotEmpty() }.toSet()
        val half = said.filter { it in MORNING || it in EVENING || it in NIGHT }
        if (said.any { it !in half && it !in ALARM_FILLER }) return null
        val hour = time?.groupValues?.get(1)?.toInt() ?: return LocalTask.AlarmDetail(LocalTask.AlarmDetail.Missing.TIME)
        val minute = time.groupValues[2].ifEmpty { "0" }.toInt()
        if (hour > 23 || minute > 59) return LocalTask.AlarmDetail(LocalTask.AlarmDetail.Missing.TIME)
        if (hour == 0 || hour > 12) return LocalTask.Alarm(hour, minute)
        val twelve = hour % 12
        val morning = half.any { it in MORNING }
        val evening = half.any { it in EVENING }
        return when {
            morning != evening -> LocalTask.Alarm(if (morning) twelve else twelve + 12, minute)
            // "12 at night" is midnight and "2 at night" comes after it.
            !morning && half.isNotEmpty() -> LocalTask.Alarm(if (hour == 12 || hour <= SMALL_HOURS) twelve else twelve + 12, minute)
            else -> LocalTask.AlarmDetail(LocalTask.AlarmDetail.Missing.HALF_OF_DAY)
        }
    }

    private const val SMALL_HOURS = 4

    // --- sums -----------------------------------------------------------------------------

    private const val NUMBER = """\d+(?:\.\d+)?"""
    private const val MAX_KEYS = 20
    private val SIGNS = listOf(
        "multiplied by|times|into|x|×|\\*|பெருக்கல்|இன்டு|गुणा|इंटू|ఇంటు|గుణకారం|ಗುಣಿಸು|ಇಂಟು|ഗുണം|ഇന്റു" to "×",
        "divided by|÷|/|வகுத்தல்|भाग|భాగించు|ಭಾಗಿಸು|ഹരണം" to "÷",
        "plus|\\+|கூட்டல்|பிளஸ்|जोड|जोड़|प्लस|ప్లస్|ಪ್ಲಸ್|പ്ലസ്" to "+",
        "minus|−|-|கழித்தல்|மைனஸ்|घटा|माइनस|మైనస్|ಮೈನಸ್|മൈനസ്" to "−",
    ).map { (said, sign) -> Regex("""(?<=\d)\s*(?:$said)\s*(?=\d)""") to sign }
    private val SUM = Regex("""$NUMBER(?: [×÷+−] $NUMBER)+""")
    private val ASKS = words("calculate calculator work what whats much எவ்வளவு कितना कितने ఎంత ಎಷ್ಟು എത്ര")
    private val SUM_FILLER = ASKS + words(
        "please can you could open the and then out is how do a sum in on using my for me it equals calculator tell",
        "எவ்வளவு என்ன கணக்கு சொல்லு है होता होते हैं बताओ అవుతుంది చెప్పు ಆಗುತ್ತದೆ ಹೇಳಿ ആണ് പറയൂ",
    )

    private fun sum(goal: String): LocalTask? {
        var text = goal.lowercase().replace(",", "").trim(' ', '.', '?', '=', '!').replace(SPACES, " ")
        val dashed = text
        for ((said, sign) in SIGNS) text = said.replace(text, " ${Regex.escapeReplacement(sign)} ")
        val found = SUM.find(text) ?: return null
        val rest = norm(text.removeRange(found.range))
        val keys = listOf("C") + found.value.replace(" ", "").map { it.toString() } + "="
        if (!only(rest, SUM_FILLER) || keys.size > MAX_KEYS) return null
        // "5-6" or "1/2" alone may be a score or a date.
        val bare = rest.isEmpty() && Regex("""[\d\s/.-]+""").matches(dashed)
        if (bare || (rest.isNotEmpty() && rest.split(' ').none { it in ASKS })) return null
        return LocalTask.Sum(keys)
    }

    /** What the sum comes to, × and ÷ before + and −. Null for a division by zero. */
    fun workedOut(keys: List<String>): BigDecimal? {
        val parts = Regex("""$NUMBER|[×÷+−]""").findAll(keys.drop(1).dropLast(1).joinToString("")).map { it.value }.toList()
        val terms = mutableListOf(BigDecimal(parts.first()))
        for ((sign, number) in parts.drop(1).chunked(2).map { it[0] to BigDecimal(it[1]) }) {
            when (sign) {
                "×" -> terms += terms.removeAt(terms.lastIndex) * number
                "÷" -> {
                    if (number.signum() == 0) return null
                    terms += terms.removeAt(terms.lastIndex).divide(number, MathContext.DECIMAL128)
                }
                else -> terms += if (sign == "+") number else number.negate()
            }
        }
        return terms.reduce(BigDecimal::add)
    }
}
