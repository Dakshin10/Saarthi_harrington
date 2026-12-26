package ai.saarthi.overlay

/**
 * U9 — the last check before a ring is drawn. Bounds come from the accessibility tree
 * (`getBoundsInScreen`), on-device text boxes or validated native geometry. The one model source is a
 * Gemini grounding box that GroundingFusion mapped on the phone and GuidanceVisualPolicy accepted; it
 * gets these same checks. A box is only ever a highlight, never a tap.
 * If any rule fails, no ring is shown and the callout asks the user to look for the item instead.
 */
object TargetGeometryValidator {
    enum class Reason { EMPTY, TOO_SMALL, OFF_SCREEN, CLIPPED, UNDER_KEYBOARD, NOT_VISIBLE, OTHER_WINDOW, STALE }

    sealed class Result {
        /** [box] is the target clipped to the safe area (status/nav bars, cutouts, keyboard). */
        data class Valid(val box: CardPlacement.RectF) : Result()
        data class Invalid(val reason: Reason) : Result()
    }

    const val MIN_SIDE_PX = 8f

    /** Largest hidden share of the target that still counts as visible. */
    const val MAX_CLIPPED_FRACTION = 0.4f

    fun validate(
        target: CardPlacement.RectF,
        screenWidth: Float,
        screenHeight: Float,
        insets: CardPlacement.Insets,
        keyboardTopPx: Float? = null,
        nodeVisibleToUser: Boolean = true,
        inGuidedWindow: Boolean = true,
        snapshotIsCurrent: Boolean = true,
    ): Result {
        val w = target.right - target.left
        val h = target.bottom - target.top
        if (w <= 0f || h <= 0f) return Result.Invalid(Reason.EMPTY)
        if (w < MIN_SIDE_PX || h < MIN_SIDE_PX) return Result.Invalid(Reason.TOO_SMALL)
        if (!snapshotIsCurrent) return Result.Invalid(Reason.STALE)
        if (!nodeVisibleToUser) return Result.Invalid(Reason.NOT_VISIBLE)
        if (!inGuidedWindow) return Result.Invalid(Reason.OTHER_WINDOW)
        if (target.right <= 0f || target.bottom <= 0f || target.left >= screenWidth || target.top >= screenHeight) {
            return Result.Invalid(Reason.OFF_SCREEN)
        }

        // Measured against the navigation bar, not the taller swipe area above it: rows there can be seen and tapped.
        @Suppress("NAME_SHADOWING")
        val insets = insets.copy(gestureBottom = insets.navigationBottom)
        val area = w * h
        val noKeyboard = CardPlacement.computeSafeBounds(screenWidth, screenHeight, 0f, 0f, insets)
        if (visibleFraction(target, noKeyboard, area) < 1f - MAX_CLIPPED_FRACTION) return Result.Invalid(Reason.CLIPPED)

        val safe = if (keyboardTopPx != null) {
            CardPlacement.computeSafeBounds(screenWidth, screenHeight, 0f, 0f, insets, true, keyboardTopPx)
        } else {
            noKeyboard
        }
        if (keyboardTopPx != null && visibleFraction(target, safe, area) < 1f - MAX_CLIPPED_FRACTION) {
            return Result.Invalid(Reason.UNDER_KEYBOARD)
        }
        return Result.Valid(
            CardPlacement.RectF(
                maxOf(target.left, safe.left),
                maxOf(target.top, safe.top),
                minOf(target.right, safe.right),
                minOf(target.bottom, safe.bottom),
            ),
        )
    }

    /** The part of [target] on the display. Saarthi's panel stays off it, even when no ring may be drawn there. */
    fun areaToKeepClear(target: CardPlacement.RectF, screenWidth: Float, screenHeight: Float): CardPlacement.RectF? {
        val seen = CardPlacement.RectF(
            maxOf(target.left, 0f), maxOf(target.top, 0f), minOf(target.right, screenWidth), minOf(target.bottom, screenHeight),
        )
        return seen.takeIf { it.right > it.left && it.bottom > it.top }
    }

    private fun visibleFraction(r: CardPlacement.RectF, bounds: CardPlacement.RectF, area: Float): Float {
        val iw = (minOf(r.right, bounds.right) - maxOf(r.left, bounds.left)).coerceAtLeast(0f)
        val ih = (minOf(r.bottom, bounds.bottom) - maxOf(r.top, bounds.top)).coerceAtLeast(0f)
        return (iw * ih) / area
    }
}
