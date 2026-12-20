package ai.saarthi.action

import ai.saarthi.action.core.ChatPrivacy
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ChatPrivacyTest {
    private val goal = "Send good morning to Ravi on WhatsApp"

    private fun mask(label: String?, view: String, pkg: String = "com.whatsapp") =
        ChatPrivacy.mask(label, "com.whatsapp:id/$view", pkg, goal)

    @Test
    fun `only the name the user said is kept`() {
        assertEquals("Ravi", mask("\u200eRavi", "contactpicker_row_name"))
        assertEquals(ChatPrivacy.HIDDEN, mask("Gopal Office", "contactpicker_row_name"))
        assertEquals(ChatPrivacy.HIDDEN, mask("Sita, Gopal, You", "contactpicker_row_status"))
        assertEquals(ChatPrivacy.HIDDEN, mask("Ravi, Sita", "recipients"))
    }

    @Test
    fun `a first name keeps the full contact name`() {
        fun shown(label: String, said: String, view: String = "contactpicker_row_name", pkg: String = "com.whatsapp") =
            ChatPrivacy.mask(label, "id/$view", pkg, said) == label
        assertTrue(shown("Nihil Mukkesh", "Tell nihil I reached safely"))
        assertTrue(shown("Nihil Mukkesh", "Send hi to Nikhil on WhatsApp"))
        assertTrue(shown("Grandson F Nihil", "Tell my grandson I'm home"))
        assertFalse(shown("Nihil Kumar", "Send hi to Nihil Mukkesh on WhatsApp"))
        assertFalse(shown("Jason", "Tell my son I reached safely"))
        assertFalse(shown("Nihil, Sita", "Tell nihil I reached safely"))
        assertFalse(shown("Safely Home", "Tell nihil I reached safely"))
    }

    @Test
    fun `contacts show only the person to call`() {
        fun contact(label: String) =
            ChatPrivacy.mask(label, "id/contact_list_item_main", "com.samsung.android.app.contacts", "call nihil")
        assertEquals("Nihil Mukkesh", contact("Nihil Mukkesh"))
        assertEquals(ChatPrivacy.HIDDEN, contact("Sita"))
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
