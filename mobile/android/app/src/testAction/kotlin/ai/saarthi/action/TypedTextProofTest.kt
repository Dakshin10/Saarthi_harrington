package ai.saarthi.action

import ai.saarthi.action.core.TextFields
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Some apps do not report the text of their own field, but still answer the keyboard. */
class TypedTextProofTest {
    @Test
    fun theKeyboardsAnswerIsProofWhenTheFieldSaysNothing() {
        assertTrue(TextFields.anyShows("biryani", { null }, { "biryani" }))
        assertTrue(TextFields.anyShows("biryani", { "Restaurant name or a dish" }, { "Biryani" }))
        assertTrue(TextFields.anyShows("biryani", { error("gone") }, { "biryani" }))
    }

    @Test
    fun noPlaceThatShowsItIsNoProof() {
        assertFalse(TextFields.anyShows("biryani", { null }, { "" }))
        assertFalse(TextFields.anyShows("biryani", { "Restaurant name" }, { error("gone") }))
    }

    @Test
    fun oldWordsThatAreStillThereMakeItAWrongSearch() {
        assertFalse(TextFields.anyShows("masala dosa", { "Biryanimasala dosa" }, gone = "Biryani"))
        assertFalse(TextFields.anyShows("masala dosa", { "masala dosa biryani" }, gone = "Biryani"))
        assertTrue(TextFields.anyShows("masala dosa", { "Masala dosa" }, gone = "Biryani"))
        assertTrue(TextFields.anyShows("biryani", { "Biryani" }, gone = "Biryani"))
        // The app may complete the words by itself.
        assertTrue(TextFields.anyShows("wikipedia", { "wikipedia.org" }, gone = "weather"))
    }
}
