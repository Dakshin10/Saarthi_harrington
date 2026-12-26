package ai.saarthi.screen

import ai.saarthi.screen.ScreenNormalizer.RawNode
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FocusedFieldTest {
    private fun node(desc: String, role: String, b: List<Double>) = RawNode(
        text = null, desc = desc, viewId = null, role = role, boundsNorm = b,
        clickable = false, checked = null, visible = true, windowPackage = "in.ride",
    )

    private val page = node("Pickup and Drop Screen", "other", listOf(0.0, 0.0, 1.0, 1.0))
    private val pickup = node("Pickup Location", "other", listOf(0.15, 0.12, 0.87, 0.16))
    private val drop = node("Enter Drop location Input Field", "other", listOf(0.15, 0.167, 0.88, 0.212))
    private val cursor = listOf(0.16, 0.17, 0.87, 0.21)

    @Test
    fun theWrappedFieldBecomesATextField() {
        val marked = FocusedField.mark(listOf(page, pickup, drop), cursor, password = false)
        assertEquals(listOf("other", "other", "edit_text"), marked.map { it.role })
        assertEquals(drop.desc, marked[2].desc)
    }

    @Test
    fun aFieldThatIsAlreadyKnownStays() {
        val nodes = listOf(page, drop.copy(role = "edit_text"))
        assertEquals(nodes, FocusedField.mark(nodes, cursor, password = false))
    }

    @Test
    fun aFieldWithNoItemAroundItIsAdded() {
        assertEquals("edit_text", FocusedField.mark(listOf(page), cursor, password = false).last().role)
    }

    @Test
    fun aWrappedPasswordFieldStillHoldsThePage() {
        val marked = FocusedField.mark(listOf(page, drop), cursor, password = true)
        val sent = requireNotNull(ScreenNormalizer.normalizeAndRedact("s", "in.ride", null, marked, keepBars = true))
        assertTrue(sent.isSensitive)
    }

    @Test
    fun anItemDescribedAsAFieldCountsOnlyWhenItIsTheOnlyOne() {
        assertEquals("edit_text", FocusedField.markDescribed(listOf(page, pickup, drop), password = false)[2].role)
        val two = listOf(drop, drop)
        assertEquals(two, FocusedField.markDescribed(two, password = false))
        val real = listOf(drop, pickup.copy(role = "edit_text"))
        assertEquals(real, FocusedField.markDescribed(real, password = false))
    }
}
