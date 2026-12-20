package ai.saarthi.action

import ai.saarthi.action.core.ChosenRows
import ai.saarthi.action.core.ViewElement
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test

class ChosenRowsTest {
    private val left = listOf(0.02f, 0.11f, 0.5f, 0.41f)
    private val right = listOf(0.5f, 0.11f, 0.98f, 0.41f)

    private fun label(id: String, text: String, bounds: List<Float>) = ViewElement(
        id = id, role = "text", text = text, desc = null, clickable = false, visible = true, boundsNorm = bounds,
    )

    private val page = listOf(label("e0", "Light", left), label("e1", "Dark", right))

    @Test
    fun `only the label in the chosen row is marked`() {
        val marked = ChosenRows.mark(page, listOf(right))
        assertEquals(listOf(null, true), marked.map { it.checked })
    }

    @Test
    fun `a page without a chosen row is left as it is`() {
        assertSame(page, ChosenRows.mark(page, emptyList()))
    }
}
