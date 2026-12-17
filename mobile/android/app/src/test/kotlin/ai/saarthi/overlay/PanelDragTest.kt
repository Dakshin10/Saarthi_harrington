package ai.saarthi.overlay

import ai.saarthi.overlay.CardPlacement.RectF
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** §23.6: the draggable guidance panel. Pure geometry; touch and windows are checked on a device. */
class PanelDragTest {
    // Portrait phone: status bar 80 px, gesture bar 60 px.
    private val portrait = CardPlacement.computeSafeBounds(1080f, 2340f, 0f, 0f, CardPlacement.Insets(statusBarTop = 80f, gestureBottom = 60f))
    private val w = 900f
    private val h = 400f

    private fun inside(r: RectF, safe: RectF) =
        r.left >= safe.left - 0.5f && r.top >= safe.top - 0.5f && r.right <= safe.right + 0.5f && r.bottom <= safe.bottom + 0.5f

    @Test fun tapIsNotADrag() {
        assertFalse(PanelDrag.isDrag(3f, 4f, touchSlopPx = 8f))
        assertTrue(PanelDrag.isDrag(6f, 7f, touchSlopPx = 8f))
    }

    @Test fun panelMovesToTopMiddleBottomLeftAndRightAndStaysInBounds() {
        val spots = listOf(0f to 0f, 0.5f to 0.5f, 0f to 1f, 1f to 0f, 1f to 1f, 0f to 0.5f, 1f to 0.5f)
        for ((fx, fy) in spots) {
            val r = PanelDrag.fromRel(PanelDrag.Rel(fx, fy), w, h, portrait)
            assertTrue("$fx,$fy -> $r", inside(r, portrait))
        }
        assertEquals(portrait.top, PanelDrag.fromRel(PanelDrag.Rel(0f, 0f), w, h, portrait).top, 0.01f)
        assertEquals(portrait.bottom, PanelDrag.fromRel(PanelDrag.Rel(0f, 1f), w, h, portrait).bottom, 0.01f)
        assertEquals(portrait.right, PanelDrag.fromRel(PanelDrag.Rel(1f, 0f), w, h, portrait).right, 0.01f)
    }

    @Test fun dragNeverLeavesTheSafeArea() {
        val panel = RectF(100f, 200f, 100f + w, 200f + h)
        val (dx, dy) = PanelDrag.clampDelta(panel, -5_000f, -5_000f, portrait)
        assertEquals(portrait.left - panel.left, dx, 0.01f)
        assertEquals(portrait.top - panel.top, dy, 0.01f)
        val (dx2, dy2) = PanelDrag.clampDelta(panel, 5_000f, 5_000f, portrait)
        assertEquals(portrait.right - panel.right, dx2, 0.01f)
        assertEquals(portrait.bottom - panel.bottom, dy2, 0.01f)
        assertEquals(10f to -20f, PanelDrag.clampDelta(panel, 10f, -20f, portrait))
    }

    @Test fun keyboardShrinksTheArea() {
        val kb = CardPlacement.computeSafeBounds(1080f, 2340f, 0f, 0f, CardPlacement.Insets(statusBarTop = 80f), keyboardVisible = true, keyboardTopScreenY = 1400f)
        val r = PanelDrag.fromRel(PanelDrag.Rel(0.5f, 1f), w, h, kb)
        assertEquals(1400f, r.bottom, 0.01f)
    }

    @Test fun rotationKeepsTheRelativeSpotAndClamps() {
        val placed = PanelDrag.fromRel(PanelDrag.Rel(0.2f, 0.9f), w, h, portrait)
        val rel = PanelDrag.toRel(placed.left, placed.top, w, h, portrait)
        assertEquals(0.2f, rel.fx, 0.001f)
        assertEquals(0.9f, rel.fy, 0.001f)
        val landscape = CardPlacement.computeSafeBounds(2340f, 1080f, 0f, 0f, CardPlacement.Insets(statusBarTop = 60f, cutoutLeft = 90f))
        val r = PanelDrag.fromRel(rel, w, h, landscape)
        assertTrue(inside(r, landscape))
        assertTrue("still near the bottom", r.top > (landscape.top + landscape.bottom) / 2f - h)
    }

    @Test fun panelTooBigForTheScreenIsPinnedToTheCorner() {
        val tiny = RectF(0f, 0f, 500f, 300f)
        val r = PanelDrag.fromRel(PanelDrag.Rel(1f, 1f), w, h, tiny)
        assertEquals(0f, r.left, 0.01f)
        assertEquals(0f, r.top, 0.01f)
    }

    @Test fun userSpotIsKeptWhenItDoesNotCoverTheTarget() {
        val panel = RectF(90f, 1800f, 990f, 2200f)
        val target = RectF(400f, 300f, 520f, 380f)
        assertEquals(panel, PanelDrag.avoidTarget(panel, target, 16f, portrait))
        assertEquals(panel, PanelDrag.avoidTarget(panel, null, 16f, portrait))
    }

    @Test fun panelDroppedOnTheTargetMovesTheShortestWayOff() {
        val target = RectF(400f, 1000f, 520f, 1080f)
        val panel = RectF(90f, 900f, 990f, 1300f)
        val moved = PanelDrag.avoidTarget(panel, target, 16f, portrait)
        val pad = RectF(384f, 984f, 536f, 1096f)
        assertFalse("must not cover the target", PanelDrag.overlaps(moved, pad))
        assertTrue(inside(moved, portrait))
        assertEquals("only moved vertically", panel.left, moved.left, 0.01f)
        assertEquals("below the target is the shorter move", 1096f, moved.top, 0.01f)
    }

    @Test fun targetNearTheTopPushesThePanelBelowIt() {
        val target = RectF(100f, 90f, 1000f, 600f)
        val panel = PanelDrag.fromRel(PanelDrag.Rel(0f, 0f), w, h, portrait)
        val moved = PanelDrag.avoidTarget(panel, target, 16f, portrait)
        assertTrue(moved.top >= 616f)
    }

    @Test fun controlsStayCentredOnADraggedCard() {
        val card = RectF(40f, 300f, 540f, 500f)
        val c = ControlsPlacement.place(1080f, 2340f, CardPlacement.Insets(statusBarTop = 80f), card, null, 300f, 120f, null, 12f)
        assertEquals((card.left + card.right) / 2f, (c.left + c.right) / 2f, 0.5f)
        assertTrue(c.top >= card.bottom)
    }
}
