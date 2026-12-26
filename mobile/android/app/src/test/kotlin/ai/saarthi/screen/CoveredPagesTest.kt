package ai.saarthi.screen

import ai.saarthi.screen.CoveredPages.Layer
import ai.saarthi.screen.ScreenNormalizer.RawNode
import org.junit.Assert.assertEquals
import org.junit.Test

/** A page drawn over another one in the same window hides it; a bar or a dialog does not. */
class CoveredPagesTest {
    private fun row(name: String, top: Double) = RawNode(
        text = name, desc = null, viewId = null, role = "text", boundsNorm = listOf(0.0, top, 1.0, top + 0.09),
        clickable = false, checked = null, visible = true,
    )

    private val home = (0..8).map { row("Dish $it", it * 0.1) }
    private fun layer(drawn: Int, items: IntRange, bottom: Double = 0.98) = Layer(drawn, 0.0, 0.0, 1.0, bottom, items)

    @Test
    fun theLowerPageIsHidden() {
        val nodes = home + (0..8).map { row("Setting $it", it * 0.1) }
        assertEquals((0..8).toSet(), CoveredPages.hidden(listOf(layer(2, 0..8), layer(14, 9..17)), nodes))
    }

    @Test
    fun theOrderOfTheListDoesNotMatter() {
        val nodes = (0..8).map { row("Setting $it", it * 0.1) } + home
        assertEquals((9..17).toSet(), CoveredPages.hidden(listOf(layer(14, 0..8), layer(2, 9..17)), nodes))
    }

    @Test
    fun anEmptyLayerWithABarHidesNothing() {
        val nodes = home + row("Delivery", 0.9)
        assertEquals(emptySet<Int>(), CoveredPages.hidden(listOf(layer(2, 0..8), layer(13, 9..9)), nodes))
    }

    @Test
    fun aSmallDialogOrAnUnknownOrderHidesNothing() {
        val nodes = home + home
        val dialog = Layer(3, 0.1, 0.3, 0.9, 0.7, 9..17)
        assertEquals(emptySet<Int>(), CoveredPages.hidden(listOf(layer(2, 0..8), dialog), nodes))
        assertEquals(emptySet<Int>(), CoveredPages.hidden(listOf(layer(0, 0..8), layer(0, 9..17)), nodes))
    }
}
