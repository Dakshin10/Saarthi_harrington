package ai.saarthi.action

import ai.saarthi.action.core.MessageEdit
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MessageEditTest {
    @Test
    fun onlyTheMessageChanges() {
        val goal = "Send good morning to myself on WhatsApp"
        assertEquals(
            "Send “good night to all” to myself on WhatsApp",
            MessageEdit.replace(goal, "good morning", "good night to all"),
        )
    }

    @Test
    fun aQuotedMessageKeepsOnePairOfQuotes() {
        val goal = "Send “good night” to myself on WhatsApp"
        assertEquals("Send “see you” to myself on WhatsApp", MessageEdit.replace(goal, "good night", "see you"))
    }

    @Test
    fun aMessageThatIsNotExactlyOnceInTheRequestCannotBeChanged() {
        assertFalse(MessageEdit.possible("send hi to hi", "hi"))
        assertFalse(MessageEdit.possible("send hello to Ravi", "hell"))
        assertFalse(MessageEdit.possible("send hello to Ravi", null))
        assertTrue(MessageEdit.possible("ரவிக்கு வணக்கம் அனுப்பு", "வணக்கம்"))
    }

    @Test
    fun quotesLineBreaksAndLongTextAreCleaned() {
        val out = MessageEdit.replace("send hi to Ravi", "hi", "a “b”\n c")
        assertEquals("send “a b c” to Ravi", out)
        val long = MessageEdit.replace("send hi to Ravi", "hi", "x".repeat(400))!!
        assertEquals(MessageEdit.MAX_CHARS, long.count { it == 'x' })
    }

    @Test
    fun anEmptyMessageIsRefused() = assertNull(MessageEdit.replace("send hi to Ravi", "hi", " “” "))
}
