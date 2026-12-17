package ai.saarthi.voice

import ai.saarthi.companion.med.RedFlagDetector
import ai.saarthi.companion.med.RedFlagRules
import ai.saarthi.companion.memory.AliasSeeds
import ai.saarthi.companion.memory.EntitySource
import ai.saarthi.companion.memory.InMemoryMemoryRepository
import ai.saarthi.companion.memory.MemoryNormalizer
import ai.saarthi.companion.memory.MemoryStore
import ai.saarthi.companion.memory.PersonResolver
import ai.saarthi.companion.memory.Resolution
import ai.saarthi.overlay.CardText
import ai.saarthi.overlay.GuidanceControls
import ai.saarthi.overlay.GuidedStrings
import ai.saarthi.overlay.HighlightGate
import ai.saarthi.overlay.OrbA11y
import ai.saarthi.perception.OcrScript
import ai.saarthi.perception.ocr.OcrScriptRouter
import ai.saarthi.safety.ScamGuard
import ai.saarthi.safety.SensitiveScreenDetector
import ai.saarthi.session.CompletionGate
import ai.saarthi.session.GuidanceSessionController
import ai.saarthi.session.TeachingHintPolicy
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.util.Locale

/** Kannada, Telugu and Malayalam reach every native branch with their own script, not English. */
class KannadaTeluguMalayalamTest {

    private val scripts = mapOf(
        "kn" to Character.UnicodeScript.KANNADA,
        "te" to Character.UnicodeScript.TELUGU,
        "ml" to Character.UnicodeScript.MALAYALAM,
    )

    private fun assertScript(lang: String, text: String) {
        val expected = scripts.getValue(lang)
        assertTrue("$lang: '$text'", IndianLanguageScript.scriptsIn(text).containsKey(expected))
    }

    @Test
    fun normalizeLangKeepsTheNewLanguages() {
        for (lang in scripts.keys) {
            assertEquals(lang, GuidedStrings.normalizeLang(lang))
            assertEquals(lang, GuidedStrings.normalizeLang("$lang-IN"))
            assertEquals(Locale(lang, "IN"), GuidedStrings.localeFor(lang))
        }
        assertEquals("ta", GuidedStrings.normalizeLang("ta_mixed"))
        assertEquals("en", GuidedStrings.normalizeLang("fr"))
    }

    @Test
    fun guidedStringsSpeakEachLanguage() {
        for (lang in scripts.keys) {
            listOf(
                GuidedStrings.stepOf(lang, 1, 3),
                GuidedStrings.languageDisplayName(lang),
                GuidedStrings.nextButton(lang),
                GuidedStrings.stopButton(lang),
                GuidedStrings.wrongTap(lang),
                GuidedStrings.sensitiveHold(lang),
                GuidedStrings.tryYourselfSpeech(lang),
                GuidedStrings.wrongSubScreen(lang, "Wi-Fi"),
                GuidedStrings.leftTargetApp(lang, "WhatsApp"),
                GuidedStrings.pressBackHint(lang, hasVisibleBack = false),
                GuidedStrings.returnToAppChip(lang, "WhatsApp"),
            ).forEach { assertScript(lang, it) }
            GuidanceSessionController.Msg.values().forEach { msg ->
                // DISABLED_TARGET speaks the recipe's own hint when one is given, so give none.
                val arg = if (msg == GuidanceSessionController.Msg.DISABLED_TARGET) null else "x"
                assertScript(lang, GuidedStrings.forMsg(lang, msg, arg))
            }
        }
    }

    @Test
    fun overlayAndSessionTextsSpeakEachLanguage() {
        for (lang in scripts.keys) {
            GuidanceControls.buttons(lang, paused = false, GuidanceControls.Available(pause = true, slower = true, help = true))
                .forEach { assertScript(lang, it.label); assertScript(lang, it.contentDescription) }
            assertScript(lang, CardText.title(ai.saarthi.net.model.StepAction.TAP, "Wi-Fi", lang, null))
            assertScript(lang, OrbA11y.label(lang, resume = true))
            assertScript(lang, HighlightGate.positionCue(listOf(0.8f, 0.05f, 0.95f, 0.1f), lang))
            assertScript(lang, CompletionGate.unverifiedText(lang))
            assertScript(lang, TeachingHintPolicy.cueFor(TeachingHintPolicy.HintLevel.FADING, lang)!!)
            assertScript(lang, SensitiveScreenDetector.localizedHaltCaption(lang))
        }
    }

    @Test
    fun reconcileFindsEachScript() {
        assertEquals("kn-IN", IndianLanguageScript.reconcile("ಇಲ್ಲಿ ಒತ್ತಿ", "en"))
        assertEquals("te-IN", IndianLanguageScript.reconcile("ఇక్కడ నొక్కండి", "en"))
        assertEquals("ml-IN", IndianLanguageScript.reconcile("ഇവിടെ തൊടൂ", "en"))
        assertEquals("en-IN", IndianLanguageScript.reconcile("illi otti", "kn-IN"))
    }

    @Test
    fun loanwordsAreSpelledInEachScript() {
        assertEquals("ವಾಟ್ಸಾಪ್ ತೆರೆಯಿರಿ", IndianLanguageScript.formatForTts("WhatsApp ತೆರೆಯಿರಿ", Locale("kn", "IN")))
        assertEquals("సెట్టింగ్స్ తెరవండి", IndianLanguageScript.formatForTts("Settings తెరవండి", Locale("te", "IN")))
        assertEquals("വൈഫൈ ഓൺ ചെയ്യൂ", IndianLanguageScript.formatForTts("Wi-Fi ഓൺ ചെയ്യൂ", Locale("ml", "IN")))
    }

    @Test
    fun controlGrammarKnowsTheNewWords() {
        mapOf(
            "ಮತ್ತೆ" to ControlGrammar.Command.REPEAT,
            "malli" to ControlGrammar.Command.REPEAT,
            "വീണ്ടും" to ControlGrammar.Command.REPEAT,
            "ಮತ್ತೆ ತೋರಿಸಿ" to ControlGrammar.Command.SHOW_AGAIN,
            "ನಿಲ್ಲಿಸಿ" to ControlGrammar.Command.STOP,
            "ఆపు" to ControlGrammar.Command.STOP,
            "നിർത്തൂ" to ControlGrammar.Command.STOP,
            "ನಿಧಾನವಾಗಿ" to ControlGrammar.Command.SLOWER,
            "ಹೌದು" to ControlGrammar.Command.YES,
            "అవును" to ControlGrammar.Command.YES,
            "ശരി" to ControlGrammar.Command.YES,
            "ಬೇಡ" to ControlGrammar.Command.NO,
            "లేదు" to ControlGrammar.Command.NO,
            "വേണ്ട" to ControlGrammar.Command.NO,
            "సహాయం" to ControlGrammar.Command.HELP,
            "കഴിഞ്ഞു" to ControlGrammar.Command.DONE,
        ).forEach { (said, command) -> assertEquals(said, command, ControlGrammar.match(said)) }
        assertNull(ControlGrammar.match("WhatsApp ತೆರೆ"))
    }

    @Test
    fun namesMeetAcrossScripts() {
        val key = MemoryNormalizer.normalize("Ravi")
        listOf("ರವಿ", "రవి", "രവി").forEach { assertEquals(it, key, MemoryNormalizer.normalize(it)) }
        assertEquals(MemoryNormalizer.normalize("Meena"), MemoryNormalizer.normalize("മീന"))
    }

    @Test
    fun callMySonInEachLanguage() {
        val store = MemoryStore(
            repo = InMemoryMemoryRepository(),
            consentOn = { true },
            aliasesFor = AliasSeeds::aliasesFor,
            normalize = MemoryNormalizer::normalize,
        )
        store.upsertPerson("Ravi", "son", "+919876543210", EntitySource.FAMILY)
        listOf("ಮಗನಿಗೆ ಕರೆ ಮಾಡಿ", "కొడుకుకి కాల్ చేయండి", "മകനെ വിളിക്കൂ").forEach { said ->
            val r = PersonResolver.resolve(said, store.people())
            assertTrue(said, r is Resolution.Resolved)
        }
    }

    @Test
    fun redFlagsInEachLanguage() {
        val file = listOf("src/main/assets/companion/redflag_rules.json", "app/src/main/assets/companion/redflag_rules.json")
            .map(::File).first { it.exists() }
        val detector = RedFlagDetector(RedFlagRules.parse(file.readText(Charsets.UTF_8)))
        assertEquals("chest_pain", detector.detect("ನನಗೆ ಎದೆನೋವು ಇದೆ")?.ruleId)
        assertEquals("chest_pain", detector.detect("ఛాతీ నొప్పిగా ఉంది")?.ruleId)
        assertEquals("breathing", detector.detect("എനിക്ക് ശ്വാസം കിട്ടുന്നില്ല")?.ruleId)
        assertEquals("heart_attack", detector.detect("అమ్మకు గుండెపోటు వచ్చింది")?.ruleId)
        assertNull(detector.detect("ನನಗೆ ಎದೆನೋವು ಇಲ್ಲ"))
        assertNull(detector.detect("ഇന്ന് നല്ല കാലാവസ്ഥ"))
    }

    @Test
    fun scamGuardWarnsInEachLanguage() {
        val alert = ScamGuard.assessText("ನಿಮ್ಮ ಕೆವೈಸಿ ಇಂದು ಬ್ಲಾಕ್ ಆಗುತ್ತದೆ", "kn")
        assertTrue(alert.triggered)
        assertEquals("ಮುಂದುವರಿಸಿ", alert.continueLabel)
        assertScript("kn", alert.captionText)
        assertNotNull(ScamGuard.assessText("డిజిటల్ అరెస్ట్ వారెంట్", "te").reason)
        val ml = ScamGuard.evaluate("com.phonepe.app", callActive = true, language = "ml")
        assertTrue(ml.triggered)
        assertScript("ml", ml.speechText)
    }

    @Test
    fun ocrReadsTheNewLanguagesWithLatin() {
        listOf("kn", "te", "ml", "kn-IN").forEach {
            assertEquals(it, OcrScript.LATIN, OcrScriptRouter.primaryScriptForLanguage(it))
        }
    }
}
