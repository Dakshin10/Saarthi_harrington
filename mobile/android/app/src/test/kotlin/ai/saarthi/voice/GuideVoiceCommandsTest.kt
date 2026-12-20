package ai.saarthi.voice

import ai.saarthi.overlay.GuidanceControls
import ai.saarthi.voice.ControlGrammar.Command
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** New mid-guide commands (WHERE, CANT_FIND, WRONG_SCREEN) and the Talk control. */
class GuideVoiceCommandsTest {
    @Test
    fun `where in en ta hi`() {
        for (s in listOf("where", "Where is it?", "where do i tap", "kahan hai", "कहाँ है", "எங்கே", "enga")) {
            assertEquals(s, Command.WHERE, ControlGrammar.match(s))
        }
    }

    @Test
    fun `can't find in en ta hi`() {
        for (s in listOf("I can't find it", "cant find it", "not there", "nahi mil raha", "नहीं मिल रहा", "கிடைக்கவில்லை", "kidaikkala")) {
            assertEquals(s, Command.CANT_FIND, ControlGrammar.match(s))
        }
    }

    @Test
    fun `wrong screen in en ta hi`() {
        for (s in listOf("wrong screen", "this is wrong", "galat screen", "गलत स्क्रीन", "தவறான திரை")) {
            assertEquals(s, Command.WRONG_SCREEN, ControlGrammar.match(s))
        }
    }

    @Test
    fun `negative cases stay unmatched or keep their old meaning`() {
        assertNull(ControlGrammar.match("no, I meant Instagram"))
        assertNull(ControlGrammar.match("where is WhatsApp settings"))
        assertNull(ControlGrammar.match("where is the font size option here"))
        assertEquals(Command.NO, ControlGrammar.match("no"))
        assertEquals(Command.REPEAT, ControlGrammar.match("repeat"))
    }

    @Test
    fun `talk control comes first and is labelled in every language`() {
        val available = GuidanceControls.Available(help = true, talk = true)
        for (lang in listOf("en", "ta", "hi", "kn", "te", "ml")) {
            val l = GuidanceControls.layout(lang, paused = false, available = available, expanded = false)
            assertEquals(GuidanceControls.Id.TALK, l.main.first().id)
            assertTrue(lang, l.main.first().label.isNotBlank() && l.main.first().contentDescription.isNotBlank())
        }
        val paused = GuidanceControls.layout("en", paused = true, available = available, expanded = false)
        assertTrue(paused.main.none { it.id == GuidanceControls.Id.TALK })
    }
}
