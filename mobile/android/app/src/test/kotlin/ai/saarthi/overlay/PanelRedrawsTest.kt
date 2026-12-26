package ai.saarthi.overlay

import org.junit.Assert.assertEquals
import org.junit.Test

/** F10: "2 / 4 Stop More" stayed on screen after "Done", over Saarthi's own home too. */
class PanelRedrawsTest {
    private val drawn = mutableListOf<String>()
    private val redraws = PanelRedraws().apply {
        controls = { drawn += "controls" }
        step = { drawn += "step" }
        layout = { drawn += "layout" }
        move = { drawn += "move" }
    }

    @Test
    fun `the mic redraws the bar while the guide is on screen`() {
        redraws.controls?.invoke()
        assertEquals(listOf("controls"), drawn)
    }

    @Test
    fun `once the bar is removed nothing can bring it back`() {
        redraws.onPanelRemoved()
        // "Anything else?" opens the mic after a guide, and Stop closes it.
        redraws.controls?.invoke()
        redraws.step?.invoke()
        redraws.layout?.invoke()
        redraws.move?.invoke()
        assertEquals(emptyList<String>(), drawn)
    }

    @Test
    fun `a new guide draws its bar again`() {
        redraws.onPanelRemoved()
        redraws.controls = { drawn += "new" }
        redraws.controls?.invoke()
        assertEquals(listOf("new"), drawn)
    }
}
