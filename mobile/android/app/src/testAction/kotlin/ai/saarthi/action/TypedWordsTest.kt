package ai.saarthi.action

import ai.saarthi.action.core.TypedWords
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TypedWordsTest {
    @Test
    fun `spaces capitals punctuation and a second spelling do not matter`() {
        assertTrue(TypedWords.hold("Old songs", "old  songs "))
        assertTrue(TypedWords.hold("biryani", "Biriyani"))
        assertTrue(TypedWords.hold("I reached home.", "i reached home"))
        assertTrue(TypedWords.hold("பழைய பாடல்கள்", "பழைய பாடல்கள் 2"))
        assertTrue(TypedWords.hold("chicken biryani", "best chicken biryani near me"))
    }

    @Test
    fun `other words short names and numbers must be right`() {
        assertFalse(TypedWords.hold("Ravi", "Rani"))
        assertFalse(TypedWords.hold("Old songs", "songs old"))
        assertFalse(TypedWords.hold("Old songs", "old"))
        assertFalse(TypedWords.hold("Old songs", ""))
        assertFalse(TypedWords.hold("9876543210", "9876543211"))
        assertFalse(TypedWords.hold("platform12", "platform13"))
        assertFalse(TypedWords.hold("station", "nation"))
        assertFalse(TypedWords.hold("", "anything"))
    }
}
