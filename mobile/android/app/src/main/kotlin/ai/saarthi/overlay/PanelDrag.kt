package ai.saarthi.overlay

import ai.saarthi.overlay.CardPlacement.RectF

/**
 * Master prompt §23.6: the guidance panel (step card plus its controls, moved as one unit) can be dragged
 * anywhere inside the usable screen. Pure math, unit-tested; [OverlayManager] applies it to the windows.
 *
 * - The user's spot is stored relative to the free travel inside the safe area ([Rel]), so after a rotation
 *   or a size change the panel keeps a sensible place and is clamped to the new bounds.
 * - The panel never leaves the safe area (status bar, cutouts, gesture bar, keyboard).
 * - A user-placed panel moves only when it would cover the highlighted target: by the shortest step that
 *   clears the target and stays in bounds. Otherwise it stays exactly where the user put it.
 * - Only movement beyond the touch slop counts as a drag, so a tap on the grip never moves anything.
 */
object PanelDrag {
    /** Top-left of the panel as a fraction (0..1) of the free travel inside the safe area, per axis. */
    data class Rel(val fx: Float, val fy: Float)

    fun isDrag(dx: Float, dy: Float, touchSlopPx: Float): Boolean = dx * dx + dy * dy > touchSlopPx * touchSlopPx

    fun clamp(left: Float, top: Float, w: Float, h: Float, safe: RectF): RectF {
        val l = left.coerceIn(safe.left, maxOf(safe.left, safe.right - w))
        val t = top.coerceIn(safe.top, maxOf(safe.top, safe.bottom - h))
        return RectF(l, t, l + w, t + h)
    }

    /** Clamped translation for a drag step, so the whole panel (union of its windows) stays inside [safe]. */
    fun clampDelta(panel: RectF, dx: Float, dy: Float, safe: RectF): Pair<Float, Float> {
        val minDx = minOf(0f, safe.left - panel.left)
        val maxDx = maxOf(0f, safe.right - panel.right)
        val minDy = minOf(0f, safe.top - panel.top)
        val maxDy = maxOf(0f, safe.bottom - panel.bottom)
        return dx.coerceIn(minDx, maxDx) to dy.coerceIn(minDy, maxDy)
    }

    fun toRel(left: Float, top: Float, w: Float, h: Float, safe: RectF): Rel {
        val travelX = safe.right - safe.left - w
        val travelY = safe.bottom - safe.top - h
        val fx = if (travelX <= 0f) 0f else ((left - safe.left) / travelX).coerceIn(0f, 1f)
        val fy = if (travelY <= 0f) 0f else ((top - safe.top) / travelY).coerceIn(0f, 1f)
        return Rel(fx, fy)
    }

    fun fromRel(rel: Rel, w: Float, h: Float, safe: RectF): RectF {
        val travelX = maxOf(0f, safe.right - safe.left - w)
        val travelY = maxOf(0f, safe.bottom - safe.top - h)
        return clamp(safe.left + rel.fx.coerceIn(0f, 1f) * travelX, safe.top + rel.fy.coerceIn(0f, 1f) * travelY, w, h, safe)
    }

    /**
     * [panel] unchanged unless it overlaps [target] grown by [paddingPx]. Then the nearest in-bounds spot
     * above, below, left or right of the target; if none exists (tiny screen) the panel stays put.
     */
    fun avoidTarget(panel: RectF, target: RectF?, paddingPx: Float, safe: RectF): RectF {
        if (target == null) return panel
        val pad = RectF(target.left - paddingPx, target.top - paddingPx, target.right + paddingPx, target.bottom + paddingPx)
        if (!overlaps(panel, pad)) return panel
        val w = panel.right - panel.left
        val h = panel.bottom - panel.top
        val options = listOf(
            panel.left to pad.top - h, // above
            panel.left to pad.bottom, // below
            pad.left - w to panel.top, // left
            pad.right to panel.top, // right
        ).map { (l, t) -> clamp(l, t, w, h, safe) }
            .filter { !overlaps(it, pad) }
        return options.minByOrNull { dist(it, panel) } ?: panel
    }

    /** True when a slide from [from] to [to] starts on, ends on or passes over [target]. */
    fun crossesTarget(from: RectF, to: RectF, target: RectF?): Boolean =
        target != null && overlaps(union(from, to), target)

    fun overlaps(a: RectF, b: RectF): Boolean = a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom

    fun union(a: RectF, b: RectF?): RectF =
        if (b == null) a else RectF(minOf(a.left, b.left), minOf(a.top, b.top), maxOf(a.right, b.right), maxOf(a.bottom, b.bottom))

    private fun dist(a: RectF, b: RectF): Float {
        val dx = a.left - b.left
        val dy = a.top - b.top
        return dx * dx + dy * dy
    }
}
