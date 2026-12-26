package ai.saarthi.action

import ai.saarthi.action.core.AppOpeningText
import ai.saarthi.action.core.AppOpeningWords
import ai.saarthi.action.core.OpeningAnswer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** What the user says while the app is still to be opened. */
class AppOpeningWordsTest {
    private fun of(text: String) = AppOpeningWords.of(text, "YouTube")

    @Test
    fun beingStuckIsUnderstoodInEveryLanguage() {
        val said = listOf(
            "I can't find it", "I can’t find it.", "I can't find YouTube", "where is YouTube?", "where is it?", "I don't know",
            "I do not know", "kidaikkala", "கிடைக்கல", "எங்கே இருக்கு", "யூடியூப் எங்கே", "தெரியல", "theriyala",
            "नहीं मिल रहा", "यूट्यूब कहाँ है", "मुझे नहीं पता", "pata nahi", "ಸಿಗುತ್ತಿಲ್ಲ", "ಗೊತ್ತಿಲ್ಲ", "ಎಲ್ಲಿದೆ",
            "కనిపించడం లేదు", "తెలియదు", "ఎక్కడ ఉంది", "കാണുന്നില്ല", "അറിയില്ല", "എവിടെ",
        )
        for (text in said) assertEquals(text, OpeningAnswer.STUCK, of(text))
    }

    @Test
    fun aYesIsAYes() {
        for (text in listOf("yes", "Yes, open it.", "yes please", "open it", "ok", "ஆமா", "haan", "हाँ खोलो", "ಹೌದು", "అవును", "അതെ")) {
            assertEquals(text, OpeningAnswer.YES, of(text))
        }
    }

    @Test
    fun aNoIsNeverTakenForAYes() {
        for (text in listOf("no", "No, show me.", "don't open it", "do not open it", "show me", "வேண்டாம்", "नहीं", "ಬೇಡ", "వద్దు", "വേണ്ട", "yes no no")) {
            assertEquals(text, OpeningAnswer.NO, of(text))
        }
    }

    @Test
    fun stopEndsTheRunAndOtherWordsMeanNothing() {
        assertEquals(OpeningAnswer.STOP, of("stop"))
        for (text in listOf("", "  ", "what a lovely day it is today", "my son is coming at five", "the song yes was by a band")) {
            assertEquals(text, null, of(text))
        }
    }

    @Test
    fun everyLineExistsInEveryLanguage() {
        for (line in AppOpeningText.Line.entries) {
            val english = AppOpeningText.get(line, "en", "YouTube")
            for (language in listOf("ta", "ta_mixed", "hi", "kn", "te", "ml")) {
                val text = AppOpeningText.get(line, language, "YouTube")
                assertNotEquals("$line $language", english, text)
                assertFalse("$line $language", "{x}" in text)
            }
        }
        assertEquals("Open YouTube.", AppOpeningText.get(AppOpeningText.Line.OPEN, "en", "YouTube"))
        assertEquals("Shall I open YouTube for you?", AppOpeningText.get(AppOpeningText.Line.OFFER, "en", "YouTube"))
        assertTrue("YouTube" in AppOpeningText.get(AppOpeningText.Line.NOT_INSTALLED, "xx", "YouTube"))
    }

    @Test
    fun theTamilWordCountsWhenTheRecogniserDropsItsEnd() {
        assertEquals(OpeningAnswer.STUCK, AppOpeningWords.of("எனக்குக் கிடைக்க", "YouTube"))
        assertEquals(null, AppOpeningWords.of("கிடைச்சிடுச்சு", "YouTube"))
    }
}
