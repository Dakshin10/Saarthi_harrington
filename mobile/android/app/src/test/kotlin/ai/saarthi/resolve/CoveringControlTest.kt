package ai.saarthi.resolve

import ai.saarthi.net.model.WindowKind
import ai.saarthi.replay.Fx
import ai.saarthi.resolve.CoveringControl.Scroll
import ai.saarthi.screen.SnapNode
import org.junit.Assert.assertEquals
import org.junit.Test

/** F7: a control of the app lies over the target, so a tap on the target would press that control. */
class CoveringControlTest {
    private val full = listOf(0f, 0f, 1f, 1f)
    private fun list(down: Boolean = true, up: Boolean = false) =
        Fx.node("list", cls = "RecyclerView", b = full).copy(scrollable = true, canScrollForward = down, canScrollBackward = up)
    private fun row(id: String, top: Float, bottom: Float) =
        Fx.node(id, clickable = true, b = listOf(0.02f, top, 0.98f, bottom), parentId = "list")
    private fun over(id: String, left: Float, top: Float, right: Float, bottom: Float) =
        Fx.node(id, clickable = true, b = listOf(left, top, right, bottom))

    private fun scroll(target: SnapNode, vararg nodes: SnapNode) =
        CoveringControl.scrollToClear(target.id, target.boundsNorm, Fx.screen("a.b", *nodes))

    // Galaxy S24 FE, Settings home, 2026-12-23: every tap on "Display" opened Search instead.
    private val display = row("display", 0.9368f, 0.9953f)
    private val search = over("search", 0.2037f, 0.9137f, 0.7963f, 0.9722f)

    @Test fun `Samsung's Search bar over Display asks for a scroll down`() {
        assertEquals(Scroll.DOWN, scroll(display, list(), display, search))
    }

    @Test fun `once scrolled clear the target is highlighted`() {
        val moved = display.copy(boundsNorm = listOf(0.02f, 0.70f, 0.98f, 0.76f))
        assertEquals(null, scroll(moved, list(), moved, search))
    }

    @Test fun `any control counts, not only a search bar`() {
        val fabRow = row("contact", 0.80f, 0.90f)
        val fab = over("fab", 0.40f, 0.79f, 0.60f, 0.89f)
        assertEquals("covers the middle", Scroll.DOWN, scroll(fabRow, list(), fabRow, fab))
        val header = over("header", 0f, 0.05f, 1f, 0.15f)
        val first = row("first", 0.10f, 0.18f)
        assertEquals("a bar at the top", Scroll.UP, scroll(first, list(up = true), first, header))
    }

    @Test fun `the target's own parts and its neighbours do not cover it`() {
        val switch = Fx.node("sw", checked = false, clickable = true, parentId = "display", b = listOf(0.4f, 0.94f, 0.9f, 0.99f))
        val next = row("next", 0.985f, 1f)
        assertEquals(null, scroll(display, list(), display, switch, next))
        assertEquals("drawn before it, so under it", null, scroll(display, search, list(), display))
    }

    @Test fun `a small overlap at the edge leaves the target usable`() {
        val row = row("chat", 0.70f, 0.80f)
        assertEquals(null, scroll(row, list(), row, over("fab", 0.88f, 0.76f, 0.98f, 0.84f)))
    }

    @Test fun `nothing is asked when scrolling cannot help`() {
        assertEquals("the end of the list", null, scroll(display, list(down = false, up = true), display, search))
        val fixed = Fx.node("fixed", clickable = true, b = display.boundsNorm)
        assertEquals("not in a list", null, scroll(fixed, list(), fixed, search))
    }

    @Test fun `plain text and invisible layers are not controls`() {
        val text = Fx.node("t", text = "Hint", b = search.boundsNorm)
        val scrim = over("scrim", 0f, 0f, 1f, 1f)
        assertEquals(null, scroll(display, list(), display, text, scrim, search.copy(visible = false)))
    }

    @Test fun `a system window over the target counts wherever it is in the tree`() {
        val bubble = over("bubble", 0.4f, 0.92f, 0.6f, 0.99f).copy(windowKind = WindowKind.SYSTEM)
        assertEquals(Scroll.DOWN, scroll(display, bubble, list(), display))
    }
}
