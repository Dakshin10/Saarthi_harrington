package ai.saarthi.action

import ai.saarthi.action.core.ChatPrivacy
import org.junit.Assert.assertEquals
import org.junit.Test

class ChatPrivacyTest {
    private val goal = "Send good morning to Ravi on WhatsApp"

    private fun mask(label: String?, view: String, pkg: String = "com.whatsapp") =
        ChatPrivacy.mask(label, "com.whatsapp:id/$view", pkg, goal)

    @Test
    fun `only the name the user said is kept`() {
        assertEquals("Ravi", mask("\u200eRavi", "contactpicker_row_name"))
        assertEquals(ChatPrivacy.HIDDEN, mask("Ravi Office", "contactpicker_row_name"))
        assertEquals(ChatPrivacy.HIDDEN, mask("Sita, Gopal, You", "contactpicker_row_status"))
        assertEquals(ChatPrivacy.HIDDEN, mask("Ravi, Sita", "recipients"))
    }

    @Test
    fun `the own chat is shown without the user's name`() {
        assertEquals("(You)", mask("Lakshmi (You)", "contactpicker_row_name"))
        assertEquals(ChatPrivacy.HIDDEN, mask("~ You", "contactpicker_row_name"))
    }

    @Test
    fun `a reused row description is never trusted`() {
        assertEquals(ChatPrivacy.HIDDEN, mask("Ravi", "contactpicker_row_container"))
    }

    @Test
    fun `other labels and other apps are untouched`() {
        assertEquals("Search", mask("Search", "menuitem_search"))
        assertEquals("Sita", mask("Sita", "contactpicker_row_name", pkg = "com.android.settings"))
        assertEquals(null, mask(null, "contactpicker_row_name"))
    }
}
