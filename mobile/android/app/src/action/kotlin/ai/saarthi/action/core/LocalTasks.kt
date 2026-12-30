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

