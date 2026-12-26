package ai.saarthi.action

import ai.saarthi.action.core.ActionCommandMapper
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.ViewElement
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** A press on one control must not land on another one that lies in it or beside it. */
class TapPointTest {
    private val w = 1080
    private val h = 2340

    private fun el(id: String, label: String, vararg b: Float, clickable: Boolean = true) =
        ViewElement(id, "other", null, label, clickable, visible = true, boundsNorm = b.toList())

    private fun view(vararg e: ViewElement) =
        SnapshotView("s", "org.example.shop", e.toList(), w, h, capturedAtMs = 0L)

    private fun point(e: ViewElement, v: SnapshotView): Pair<Float, Float> {
        val (x, y) = ActionCommandMapper.clearPoint(e, v)!!
        return x / w to y / h
    }

    @Test fun `the add button in the middle of a product card is not pressed`() {
        // Places measured on a real phone: the press put a product into the cart.
        val card = el("e32", "Filter coffee, 200 g", 0.029f, 0.337f, 0.324f, 0.704f)
        val add = el("e39", "ADD", 0.194f, 0.500f, 0.324f, 0.518f)
        val wish = el("e33", "Add to wishlist", 0.256f, 0.342f, 0.314f, 0.369f)
        val (x, y) = point(card, view(card, add, wish))
        assertTrue("inside the card", x in 0.029f..0.324f && y in 0.337f..0.704f)
        assertFalse("near ADD: $x $y", x > 0.165f && y in 0.470f..0.548f)
        assertFalse("near the heart: $x $y", x > 0.22f && y < 0.385f)
    }

    @Test fun `a link beside the microphone is pressed away from it`() {
        val link = el("e45", "Wikipedia", 0.775f, 0.913f, 0.826f, 0.937f)
        val mic = el("e51", "Microphone", 0.693f, 0.933f, 0.784f, 0.976f)
        val (x, y) = point(link, view(link, mic))
        assertTrue(x in 0.775f..0.826f && y in 0.913f..0.937f)
        // Its touch area (48 dp, 135 px here) ends at x 0.801 and begins at y 0.926. The centre of the
        // link is only 1.5 px away from it, and a real press there reached the microphone.
        assertTrue("near the microphone: $x $y", x > 0.811f || y < 0.921f)
    }

    @Test fun `a control on its own is pressed in the centre`() {
        val row = el("e1", "Battery", 0f, 0.3f, 1f, 0.36f)
        val page = el("e0", "", 0f, 0f, 1f, 1f)
        val text = el("e2", "Battery and usage", 0.4f, 0.31f, 0.6f, 0.35f, clickable = false)
        val (x, y) = point(row, view(page, row, text, el("e3", "Storage", 0f, 0.36f, 1f, 0.42f)))
        assertEquals(0.5f, x, 1e-4f)
        assertEquals(0.33f, y, 1e-4f)
    }

    @Test fun `without a free point the centre is used`() {
        val chip = el("e1", "Cotton", 0.40f, 0.300f, 0.46f, 0.310f)
        val cover = el("e2", "Linen", 0.40f, 0.301f, 0.46f, 0.312f)
        val (x, y) = point(chip, view(chip, cover))
        assertEquals(0.43f, x, 1e-4f)
        assertEquals(0.305f, y, 1e-4f)
    }
}
