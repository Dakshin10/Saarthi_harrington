package ai.saarthi.screen

import ai.saarthi.screen.FrontWindow.Win
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FrontWindowTest {
    @Test
    fun aSmallBubbleOverThePageIsNotTheFrontApp() {
        assertEquals(1, FrontWindow.pick(listOf(Win(0.006f, false), Win(1f, true))))
        assertEquals("a small dialog in use is", 0, FrontWindow.pick(listOf(Win(0.05f, true), Win(1f, false))))
        assertEquals("a half screen is", 0, FrontWindow.pick(listOf(Win(0.5f, false), Win(1f, true))))
        assertEquals("nothing else to read", 0, FrontWindow.pick(listOf(Win(0.006f, false))))
        assertEquals(-1, FrontWindow.pick(emptyList()))
    }

    private fun node(label: String, top: Double, clickable: Boolean) = ScreenNormalizer.RawNode(
        text = label, desc = null, viewId = null, role = "button",
        boundsNorm = listOf(0.1, top, 0.9, top + 0.05), clickable = clickable, checked = null, visible = true,
    )

    @Test
    fun onALongPageTheButtonsInTheBarsAreKept() {
        val chats = (1..70).map { node("Item $it", 0.2 + 0.008 * it, clickable = false) }
        val nodes = chats + node("More options", 0.05, clickable = true) + node("Not a button", 0.05, clickable = false)
        fun labels(keepBars: Boolean) = ScreenNormalizer
            .normalizeAndRedact("s", "com.example.app", null, nodes, keepBars = keepBars)!!.elements.filterNot { it.leftOut }.map { it.text }
        assertTrue("More options" !in labels(false))
        val kept = labels(true)
        assertEquals(ScreenNormalizer.MAX_ELEMENTS, kept.size)
        assertEquals("More options", kept.last())
        assertEquals("Item 1", kept.first())
    }

    @Test
    fun aScreenThatStaysOnThePhoneIsReadWhole() {
        val icons = (1..110).map { node("App $it", 0.2, clickable = true) }
        val whole = ScreenNormalizer.normalizeAndRedact(
            "s", "com.example.home", null, icons, keepBars = true, maxElements = ScreenNormalizer.MAX_LOCAL_ELEMENTS,
        )!!
        assertEquals("App 110", whole.elements.last().text)
        assertEquals(110, whole.elements.size)
    }
}
