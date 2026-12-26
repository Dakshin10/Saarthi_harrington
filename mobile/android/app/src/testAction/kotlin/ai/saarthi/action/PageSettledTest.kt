package ai.saarthi.action

import ai.saarthi.action.core.PageSettled
import ai.saarthi.action.core.Pane
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.WindowCover
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PageSettledTest {
    private val old = view("a", "com.x", el("e0", "Open"), el("e1", "Close", row = 1))
    private val new = view("b", "com.x", *(0..9).map { el("e$it", "Row $it", row = it) }.toTypedArray())
    private val banner = view("c", "com.x", *(0..9).map { el("e$it", if (it == 0) "Offer!" else "Row $it", row = it) }.toTypedArray())
    private val empty = view("d", "com.x")

    private fun ready(last: SnapshotView?, now: SnapshotView, before: SnapshotView? = old, ms: Long = 500) = PageSettled.ready(last, now, before, ms)

    @Test
    fun `a new page is read as soon as two looks are alike`() {
        assertFalse(ready(null, new))
        assertFalse(ready(old, new))
        assertTrue(ready(new, new))
        assertTrue("one changing banner does not hold it up", ready(new, banner))
    }

    @Test
    fun `an unchanged or empty page gets more time`() {
        assertFalse(ready(old, old))
        assertTrue(ready(old, old, ms = PageSettled.NO_CHANGE_MS))
        assertTrue("typing or scrolling need not change it", ready(old, old, before = null))
        assertFalse(ready(empty, empty, ms = PageSettled.NO_CHANGE_MS))
        assertTrue(ready(null, empty, ms = PageSettled.LIMIT_MS))
    }

    @Test
    fun `a notification covers what is under it and bars do not`() {
        val app = Pane(1, system = false, 0f, 0f, 1f, 1f)
        val headsUp = Pane(5, system = true, 0.03f, 0.03f, 0.97f, 0.2f)
        assertTrue(WindowCover.covers(listOf(app, headsUp), 0.5f, 0.1f))
        assertFalse(WindowCover.covers(listOf(app, headsUp), 0.5f, 0.4f))
        assertFalse("below the app", WindowCover.covers(listOf(app, headsUp.copy(layer = 0)), 0.5f, 0.1f))
        val harmless = listOf(
            Pane(5, true, 0f, 0f, 1f, 0.04f), Pane(5, true, 0f, 0.94f, 1f, 1f), Pane(5, true, 0.97f, 0.1f, 1f, 0.6f), Pane(5, true, 0f, 0f, 1f, 1f),
        )
        for (bar in harmless) assertEquals("$bar", false, WindowCover.covers(listOf(app, bar), 0.98f, 0.95f) || WindowCover.covers(listOf(app, bar), 0.98f, 0.03f) || WindowCover.covers(listOf(app, bar), 0.98f, 0.3f))
    }
}
