package ai.saarthi.overlay

import android.content.Context
import android.graphics.Typeface
import android.graphics.fonts.Font
import android.graphics.fonts.FontFamily
import android.graphics.fonts.FontStyle
import android.os.Build
import android.widget.TextView

/**
 * Bundled Noto fonts for the overlay (U3): the same files Flutter bundles (pubspec.yaml),
 * read from flutter_assets so the APK carries one copy. API 29+ builds a real per-glyph fallback
 * chain (Latin → Tamil → Devanagari → Kannada → Telugu → Malayalam); older APIs pick the face for the text's dominant script.
 * Any load failure falls back to the system default (never crashes the overlay).
 */
object SaarthiFonts {
    enum class Script(val file: String) {
        LATIN("NotoSans"),
        TAMIL("NotoSansTamil"),
        DEVANAGARI("NotoSansDevanagari"),
        KANNADA("NotoSansKannada"),
        TELUGU("NotoSansTelugu"),
        MALAYALAM("NotoSansMalayalam"),
    }

    fun assetPath(script: Script, bold: Boolean): String =
        "flutter_assets/assets/fonts/${script.file}-${if (bold) "Bold" else "Regular"}.ttf"

    /** The Indic script with the most letters wins; Latin otherwise (app names stay Latin either way). */
    fun dominantScript(text: String): Script {
        val counts = IntArray(Script.values().size)
        for (ch in text) {
            val script = when (ch.code) {
                in 0x0B80..0x0BFF -> Script.TAMIL
                in 0x0900..0x097F -> Script.DEVANAGARI
                in 0x0C80..0x0CFF -> Script.KANNADA
                in 0x0C00..0x0C7F -> Script.TELUGU
                in 0x0D00..0x0D7F -> Script.MALAYALAM
                else -> null
            } ?: continue
            counts[script.ordinal]++
        }
        // Ties keep the earlier script (Tamil before Devanagari), as before.
        var best = Script.LATIN
        for (s in Script.values()) if (s != Script.LATIN && counts[s.ordinal] > counts[best.ordinal]) best = s
        return best
    }

    private val cache = HashMap<String, Typeface?>()

    @Synchronized
    private fun single(context: Context, script: Script, bold: Boolean): Typeface? =
        cache.getOrPut("${script.name}:$bold") {
            runCatching { Typeface.createFromAsset(context.assets, assetPath(script, bold)) }.getOrNull()
        }

    @Synchronized
    private fun chain(context: Context, bold: Boolean): Typeface? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) return null
        return cache.getOrPut("chain:$bold") {
            runCatching {
                fun family(s: Script) = FontFamily.Builder(Font.Builder(context.assets, assetPath(s, bold)).build()).build()
                val weight = if (bold) FontStyle.FONT_WEIGHT_BOLD else FontStyle.FONT_WEIGHT_NORMAL
                Typeface.CustomFallbackBuilder(family(Script.LATIN))
                    .addCustomFallback(family(Script.TAMIL))
                    .addCustomFallback(family(Script.DEVANAGARI))
                    .addCustomFallback(family(Script.KANNADA))
                    .addCustomFallback(family(Script.TELUGU))
                    .addCustomFallback(family(Script.MALAYALAM))
                    .setStyle(FontStyle(weight, FontStyle.FONT_SLANT_UPRIGHT))
                    .build()
            }.getOrNull()
        }
    }

    /** Typeface for [text]: the full fallback chain on API 29+, else the dominant-script face. */
    fun typefaceFor(context: Context, text: CharSequence, bold: Boolean): Typeface =
        chain(context, bold)
            ?: single(context, dominantScript(text.toString()), bold)
            ?: if (bold) Typeface.DEFAULT_BOLD else Typeface.DEFAULT

    /** Applies the bundled face to [view] for its current text. Call after setText. */
    fun apply(view: TextView, bold: Boolean) {
        view.typeface = typefaceFor(view.context, view.text ?: "", bold)
    }
}
