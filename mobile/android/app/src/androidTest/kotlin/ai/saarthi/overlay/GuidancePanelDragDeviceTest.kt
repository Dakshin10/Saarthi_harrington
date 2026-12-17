package ai.saarthi.overlay

import android.graphics.RectF
import android.os.SystemClock
import android.view.InputDevice
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Master prompt §23.6 on a real phone: the guidance panel is dragged by its grip with REAL injected touch
 * events through the system input pipeline, then checked in window coordinates.
 *
 * Proves: drag start/move/end, bounds clamping, target collision (the panel moves off the highlighted target),
 * a tap on the grip does not move it, the spot survives the next step, and the callout window stays
 * NOT_TOUCHABLE (app touches pass through it). Rotation is covered by unit tests only.
 */
@RunWith(AndroidJUnit4::class)
class GuidancePanelDragDeviceTest {
    private val instr = InstrumentationRegistry.getInstrumentation()
    private val context = instr.targetContext
    private lateinit var om: OverlayManager
    private val density = context.resources.displayMetrics.density

    @Before fun setUp() {
        om = OverlayManager(context)
        assumeTrue("overlay permission needed", om.canDrawOverlays())
    }

    @After fun tearDown() {
        instr.runOnMainSync { om.hideAll() }
    }

    private fun show(caption: String, target: RectF?) {
        instr.runOnMainSync {
            om.showStep(
                stepIndex = 1, stepTotal = 3, captionText = caption, targetBoundsPx = target,
                onRepeat = {}, onBack = {}, onStop = {},
            )
        }
        settle()
    }

    private fun settle() {
        instr.waitForIdleSync()
        SystemClock.sleep(600)
        instr.waitForIdleSync()
    }

    private fun <T> field(name: String): T? {
        val f = OverlayManager::class.java.getDeclaredField(name)
        f.isAccessible = true
        @Suppress("UNCHECKED_CAST")
        return f.get(om) as T?
    }

    private fun cardParams(): WindowManager.LayoutParams = field<WindowManager.LayoutParams>("stepCardParams")!!

    private fun cardRect(): RectF {
        val v = field<View>("stepCardView")!!
        val p = cardParams()
        return RectF(p.x.toFloat(), p.y.toFloat(), (p.x + v.width).toFloat(), (p.y + v.height).toFloat())
    }

    private fun gripCentre(): Pair<Float, Float> {
        val controls = field<GuidanceControlsView>("controlsView")!!
        val f = GuidanceControlsView::class.java.getDeclaredField("dragHandle")
        f.isAccessible = true
        val grip = f.get(controls) as View
        val loc = IntArray(2)
        instr.runOnMainSync { grip.getLocationOnScreen(loc) }
        assertTrue("grip is laid out", grip.width > 0 && grip.height > 0)
        return (loc[0] + grip.width / 2f) to (loc[1] + grip.height / 2f)
    }

    private fun inject(action: Int, x: Float, y: Float, down: Long) {
        val e = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action, x, y, 0)
        e.source = InputDevice.SOURCE_TOUCHSCREEN
        assertTrue("event injected", instr.uiAutomation.injectInputEvent(e, true))
        e.recycle()
    }

    private fun drag(fromX: Float, fromY: Float, toX: Float, toY: Float, steps: Int = 24) {
        val down = SystemClock.uptimeMillis()
        inject(MotionEvent.ACTION_DOWN, fromX, fromY, down)
        for (i in 1..steps) {
            val t = i / steps.toFloat()
            inject(MotionEvent.ACTION_MOVE, fromX + (toX - fromX) * t, fromY + (toY - fromY) * t, down)
            SystemClock.sleep(8)
        }
        inject(MotionEvent.ACTION_UP, toX, toY, down)
        settle()
    }

    private fun safeBounds(): RectF {
        val m = context.getSystemService(WindowManager::class.java).currentWindowMetrics
        val ins = m.windowInsets.getInsetsIgnoringVisibility(
            android.view.WindowInsets.Type.statusBars() or android.view.WindowInsets.Type.navigationBars() or
                android.view.WindowInsets.Type.displayCutout(),
        )
        val b = m.bounds
        return RectF(ins.left.toFloat(), ins.top.toFloat(), (b.width() - ins.right).toFloat(), (b.height() - ins.bottom).toFloat())
    }

    private fun assertInside(r: RectF, safe: RectF) {
        assertTrue("panel $r inside $safe", r.left >= safe.left - 1 && r.top >= safe.top - 1 && r.right <= safe.right + 1 && r.bottom <= safe.bottom + 1)
    }

    @Test fun panelDragsWithRealTouchesStaysInBoundsAndAvoidsTheTarget() {
        val safe = safeBounds()
        // Target in the upper-middle area of the screen; the panel starts in automatic placement below it.
        val target = RectF(safe.left + 60 * density, safe.top + 180 * density, safe.left + 160 * density, safe.top + 230 * density)
        show("Tap the search icon at the top.", target)
        val start = cardRect()
        val callout = cardParams()
        assertTrue(
            "callout lets app touches through",
            callout.flags and WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE != 0,
        )

        // 1. A tap on the grip moves nothing.
        val (gx, gy) = gripCentre()
        val down = SystemClock.uptimeMillis()
        inject(MotionEvent.ACTION_DOWN, gx, gy, down)
        inject(MotionEvent.ACTION_UP, gx, gy, down)
        settle()
        assertEquals("tap is not a drag", start, cardRect())

        // 2. Drag far past the top-left corner: clamped inside the safe area and moved off the target.
        drag(gx, gy, gx - 5_000f, gy - 5_000f)
        val top = cardRect()
        assertInside(top, safe)
        assertTrue("moved up", top.top < start.top)
        val pad = 16 * density
        val padded = RectF(target.left - pad, target.top - pad, target.right + pad, target.bottom + pad)
        assertFalse("panel must not cover the highlighted target: $top vs $padded", RectF.intersects(top, padded))

        // 3. Drag to the bottom-right: clamped, and the spot survives the next step.
        val (gx2, gy2) = gripCentre()
        drag(gx2, gy2, gx2 + 5_000f, gy2 + 5_000f)
        val bottom = cardRect()
        assertInside(bottom, safe)
        assertTrue("moved down", bottom.top > top.top)
        show("Now type what you want to find.", null)
        val next = cardRect()
        assertEquals("same spot on the next step (x)", bottom.left, next.left, 2 * density)
        assertTrue("same area on the next step (y)", kotlin.math.abs(next.top - bottom.top) < 120 * density)

        // 4. The Move button returns the panel to automatic placement (TalkBack path): no user spot left.
        instr.runOnMainSync { field<() -> Unit>("moveCardAction")?.invoke() }
        settle()
        assertEquals(null, field<PanelDrag.Rel>("userPanelRel"))
    }
}
