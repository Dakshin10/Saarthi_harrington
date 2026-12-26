package ai.saarthi.overlay

import ai.saarthi.overlay.CardPlacement.RectF
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Device run 2026-12-23 (1080x2340, swipe navigation): "Display" was the last row of Settings, under Saarthi's
 * own panel. Its box was refused because it reached into the swipe area, so the panel was placed as if there
 * were no target, on top of it.
 */
class CoveredTargetTest {
    private val w = 1080f
    private val h = 2340f
    private val insets = CardPlacement.Insets(statusBarTop = 92f, gestureBottom = 84f, navigationBottom = 39f)
    private val display = RectF(178f, 2229f, 352f, 2292f)
    private val panelH = 420f

    private fun place(target: RectF) = CardPlacement.computeBannerPlacement(
        screenWidth = w, screenHeight = h, targetInScreen = target, bannerHeight = panelH, insets = insets,
        collisionPaddingPx = CardPlacement.neighbourPadding(target, 120f),
        preferBottom = CardPlacement.preferBottomFor(target, h),
    ).cardRect

    @Test fun `a row in the swipe area but above the navigation bar can be highlighted`() {
        assertEquals(TargetGeometryValidator.Result.Valid(display), TargetGeometryValidator.validate(display, w, h, insets))
    }

    @Test fun `a row behind the navigation bar is still refused`() {
        val r = TargetGeometryValidator.validate(RectF(0f, 2290f, 1080f, 2340f), w, h, insets)
        assertEquals(TargetGeometryValidator.Result.Invalid(TargetGeometryValidator.Reason.CLIPPED), r)
    }

    @Test fun `the panel keeps clear of a target even when no ring may be drawn on it`() {
        val behindNavBar = RectF(0f, 2290f, 1080f, 2380f)
        val clear = TargetGeometryValidator.areaToKeepClear(behindNavBar, w, h)!!
        assertEquals(RectF(0f, 2290f, 1080f, 2340f), clear)
        assertFalse(PanelDrag.overlaps(place(clear), clear))
        assertFalse(PanelDrag.overlaps(place(display), display))
    }

    @Test fun `a box that is empty or off the screen keeps nothing clear`() {
        assertNull(TargetGeometryValidator.areaToKeepClear(RectF(10f, 10f, 10f, 50f), w, h))
        assertNull(TargetGeometryValidator.areaToKeepClear(RectF(0f, 2400f, 300f, 2500f), w, h))
    }

    @Test fun `a panel on the target, or sliding across it, moves at once so the ring comes after`() {
        val bottom = RectF(90f, 1800f, 990f, 2250f)
        val top = RectF(90f, 120f, 990f, 570f)
        assertTrue("on it", PanelDrag.crossesTarget(bottom, top, display))
        assertTrue("across it", PanelDrag.crossesTarget(bottom, top, RectF(0f, 1000f, 1080f, 1100f)))
        assertFalse("never near it", PanelDrag.crossesTarget(bottom, RectF(90f, 1500f, 990f, 1950f), RectF(0f, 300f, 1080f, 400f)))
        assertFalse(PanelDrag.crossesTarget(bottom, top, null))
    }
}
