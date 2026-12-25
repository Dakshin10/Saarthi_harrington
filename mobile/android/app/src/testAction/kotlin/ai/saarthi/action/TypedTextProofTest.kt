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
}
