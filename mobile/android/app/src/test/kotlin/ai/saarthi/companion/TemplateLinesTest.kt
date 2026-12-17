package ai.saarthi.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class TemplateLinesTest {

    private val dir = listOf(File("src/main/assets/companion"), File("app/src/main/assets/companion")).first { it.exists() }
    private val lines = TemplateLines(TemplateLines.SUPPORTED.associateWith { lang ->
        TemplateLines.parse(File(dir, "templates.$lang.json").readText(Charsets.UTF_8))
    })
    private val placeholder = Regex("""\{[a-z_]+}""")

    @Test
    fun everyKeyExistsInEverySupportedLanguage() {
        val en = lines.keys("en")
        assertTrue(en.isNotEmpty())
        assertEquals(listOf("en", "ta", "hi", "kn", "te", "ml"), TemplateLines.SUPPORTED)
        TemplateLines.SUPPORTED.forEach { lang -> assertEquals(lang, en, lines.keys(lang)) }
    }

    @Test
    fun kannadaTeluguMalayalamAreNativeNotEnglish() {
        listOf("kn", "te", "ml").forEach { lang ->
            assertEquals(lang, TemplateLines.normalize("$lang-IN"))
            lines.keys("en").forEach { key ->
                val text = lines.raw(key, lang)
                assertTrue("$lang/$key", text.isNotBlank())
                if (key != "scam.button.helpline" && key != "redflag.button.ambulance") {
                    assertTrue("$lang/$key is English", text != lines.raw(key, "en"))
                }
            }
        }
    }

    @Test
    fun everyTamilAndHindiLineCarriesAReviewFlag() {
        listOf("ta", "hi", "kn", "te", "ml").forEach { lang ->
            lines.keys(lang).forEach { key ->
                assertEquals("$lang/$key", "NEEDS NATIVE REVIEW", lines.review(key, lang))
            }
        }
    }

    @Test
    fun placeholdersMatchAcrossLanguages() {
        lines.keys("en").forEach { key ->
            val en = placeholder.findAll(lines.raw(key, "en")).map { it.value }.toSet()
            listOf("ta", "hi", "kn", "te", "ml").forEach { lang ->
                val other = placeholder.findAll(lines.raw(key, lang)).map { it.value }.toSet()
                assertEquals("$lang/$key", en, other)
            }
        }
    }

    @Test
    fun everyScamTypeAndEveryConsentHasALine() {
        ai.saarthi.companion.scam.ScamType.values().forEach { t ->
            assertTrue(t.wire, "scam.warn.${t.wire}" in lines.keys("en"))
        }
        ConsentKey.values().forEach { k ->
            assertTrue(k.wire, "consent.${k.wire}.disclosure" in lines.keys("en"))
        }
    }

    @Test
    fun fillsVariablesAndFallsBackToEnglish() {
        assertEquals("Shall I call Karthik?", lines.text("scam.followup.call_family", "en", mapOf("family" to "Karthik")))
        assertTrue(lines.text("scam.followup.call_family", "ta", mapOf("family" to "Karthik")).startsWith("Karthik"))
        assertEquals(lines.text("scam.high", "en"), lines.text("scam.high", "fr"))
        assertEquals("", lines.text("no.such.key", "en"))
    }
}
