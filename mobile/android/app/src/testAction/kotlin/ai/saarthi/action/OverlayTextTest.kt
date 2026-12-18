package ai.saarthi.action

import ai.saarthi.action.core.OverlayText
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class OverlayTextTest {
    @Test
    fun everyKeyIsWrittenInAllSixLanguages() {
        for (key in OverlayText.Key.values()) {
            val en = OverlayText.get(key, "en")
            for (lang in listOf("ta", "hi", "kn", "te", "ml")) {
                assertNotEquals("$key/$lang", en, OverlayText.get(key, lang))
            }
        }
    }

    @Test
    fun romanizedTamilAndUnknownCodesFallBackToEnglish() {
        assertEquals("Stop", OverlayText.get(OverlayText.Key.STOP, "ta_mixed"))
        assertEquals("Stop", OverlayText.get(OverlayText.Key.STOP, "xx"))
        assertEquals("நிறுத்து", OverlayText.get(OverlayText.Key.STOP, "ta"))
    }
}
