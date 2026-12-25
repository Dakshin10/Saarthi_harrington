package ai.saarthi.screen

import ai.saarthi.screen.ScreenNormalizer.RawNode
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** A page with more than 60 items: the search box near its end is still sent, with its tap box. */
class CrowdedPageTest {
    private fun node(
        text: String?,
        clickable: Boolean = false,
        box: Int? = null,
        role: String = "text",
        y: Double = 0.5,
    ) = RawNode(
        text = text, desc = null, viewId = null, role = role, boundsNorm = listOf(0.0, y, 1.0, y + 0.02),
        clickable = clickable, checked = null, visible = true, clickableAncestorId = box?.let { "e$it" },
        windowPackage = "in.food",
    )

    private fun send(nodes: List<RawNode>) =
        requireNotNull(ScreenNormalizer.normalizeAndRedact("s", "in.food", null, nodes, keepBars = true))

    private fun firstOf(nodes: List<RawNode>) = send(nodes).let { s -> s.copy(elements = s.elements.filterNot { it.leftOut }) }

    private val feed = (0 until 90).map { node("Dish $it", clickable = true) }

    @Test
    fun theSearchBoxSurvivesTheCutWithTheBoxThatTakesTheTap() {
        val sent = firstOf(feed + node(null, clickable = true, role = "button", y = 0.2) +
            node("Search for products", box = 90, y = 0.2) + node("Filter"))
        assertEquals(60, sent.elements.size)
        val search = sent.elements.first { it.text == "Search for products" }
        val box = sent.elements.first { it.id == search.clickableAncestorId }
        assertTrue(box.clickable)
        assertEquals("button", box.role)
    }

    @Test
    fun aTextFieldSurvivesTheCut() {
        val sent = firstOf(feed + node(null, clickable = true, role = "edit_text", y = 0.2))
        assertNotNull(sent.elements.firstOrNull { it.role == "edit_text" })
    }

    @Test
    fun theBarButtonsAreStillKept() {
        val sent = firstOf(feed + node("Search here", y = 0.3) + node("More options", clickable = true, y = 0.05))
        assertNotNull(sent.elements.firstOrNull { it.text == "More options" })
        assertNotNull(sent.elements.firstOrNull { it.text == "Search here" })
        assertEquals(60, sent.elements.size)
    }

    @Test
    fun aTabWhoseNameIsATextInsideItsBoxIsKept() {
        val sent = firstOf(feed + node(null, clickable = true, role = "other", y = 0.9) + node("Activity", box = 90, y = 0.9))
        val tab = sent.elements.first { it.text == "Activity" }
        assertTrue(sent.elements.first { it.id == tab.clickableAncestorId }.clickable)
        assertEquals(60, sent.elements.size)
    }

    /** Gmail's inbox: "Compose" floats over the list and begins above the bottom bar. */
    @Test
    fun aFloatingButtonOutsideTheListIsKept() {
        val mails = (0 until 70).map { node("Mail $it", clickable = true).copy(inList = true) }
        val sent = firstOf(mails + node("Compose", clickable = true, role = "button", y = 0.849))
        assertEquals(60, sent.elements.size)
        assertFalse(sent.elements.first { it.text == "Compose" }.inList)
        assertEquals("the end of the list goes first", "Mail 58", sent.elements.last { it.inList }.text)
    }

    @Test
    fun plainTextOutsideTheListStaysToo() {
        val mails = (0 until 70).map { node("Mail $it", clickable = true).copy(inList = true) }
        assertNotNull(firstOf(mails + node("Inbox full", y = 0.5)).elements.firstOrNull { it.text == "Inbox full" })
    }

    private fun rows(count: Int) = (0 until count).flatMap { i -> listOf(node(null, clickable = true), node("Row $i", box = 2 * i)) }

    @Test
    fun theRestIsSentAsLeftOutWithItsOwnIds() {
        val all = send(rows(70)).elements
        assertEquals(140, all.size)
        assertEquals(60, all.indexOfFirst { it.leftOut })
        assertEquals(all.indices.map { "e$it" }, all.map { it.id })
        val last = all.first { it.text == "Row 69" }
        assertTrue(all.first { it.id == last.clickableAncestorId }.clickable)
        assertEquals("never more than the server takes", 160, send(rows(120)).elements.size)
    }

    @Test
    fun aPartWhoseBoxWasLeftOutPointsNowhere() {
        val hidden = node(null, clickable = true).copy(visible = false)
        val sent = firstOf(listOf(hidden, node("Card", box = 0), node(null, clickable = true), node("Food", box = 2)))
        assertEquals(listOf(null, null, "e1"), sent.elements.map { it.clickableAncestorId })
    }
}
