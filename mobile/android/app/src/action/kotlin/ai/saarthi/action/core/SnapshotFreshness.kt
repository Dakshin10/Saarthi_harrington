package ai.saarthi.action.core

import kotlin.math.abs

/**
 * Is the screen a step was planned on still the screen we are about to touch?
 *
 * Element ids are indices into one snapshot, so an id alone proves nothing on a newer capture.
 * Before every step the phone captures again and re-identifies the planned element by id plus
 * label plus role. If that fails, the step is not run and the server re-plans.
 */
object SnapshotFreshness {
    /** Up to this age a plan is trusted to fit the screen. An older one must pass [sameScreen]. */
    const val MAX_AGE_MS = 5_000L

    /** A plan older than this is never used, whatever is on the screen. */
    const val MAX_PLAN_AGE_MS = 30_000L

    fun isStale(view: SnapshotView, nowMs: Long): Boolean =
        nowMs - view.capturedAtMs > MAX_AGE_MS || nowMs < view.capturedAtMs

    /**
     * May a plan made on [planned] still run after a slow answer? Only when the screen shows the
     * same things in the same places as when it was planned.
     */
    fun sameScreen(planned: SnapshotView, fresh: SnapshotView, nowMs: Long): Boolean =
        nowMs - planned.capturedAtMs in 0..MAX_PLAN_AGE_MS &&
            !fresh.sensitive && planned.packageName == fresh.packageName &&
            shown(planned) == shown(fresh)

    private fun shown(view: SnapshotView) =
        view.elements.filter { it.visible }.map { listOf(it.role, it.label, it.checked, it.boundsNorm) }

    /**
     * The planned element on a fresh capture: the same id with the same label and role, or else
     * the only element with that label and role. Null when it is gone or ambiguous.
     */
    fun reidentify(planned: ViewElement, fresh: SnapshotView): ViewElement? {
        val sameId = fresh.element(planned.id)
        if (sameId != null && sameId.visible && same(planned, sameId)) return sameId
        // The keyboard moves the empty page of a note: the only empty field is still that one.
        if (planned.label.isEmpty() && planned.isEditable) {
            return fresh.elements.singleOrNull { it.visible && it.isEditable }
                ?.takeIf { it.label.isEmpty() && sameWidth(planned.boundsNorm, it.boundsNorm) }
        }
        if (planned.label.isEmpty()) return null // an unlabeled element cannot be found again safely
        val matches = fresh.elements.filter { it.visible && same(planned, it) }
        return matches.singleOrNull()
    }

    /** Without a label only the place tells two elements apart: ids shift when a popup opens. */
    private fun same(a: ViewElement, b: ViewElement): Boolean =
        a.role == b.role && a.label.equals(b.label, ignoreCase = true) &&
            (a.label.isNotEmpty() || samePlace(a.boundsNorm, b.boundsNorm))

    /** The keyboard moves and shortens a field, but keeps its left and right edge. */
    private fun sameWidth(a: List<Float>, b: List<Float>): Boolean =
        a.size == 4 && b.size == 4 && abs(a[0] - b[0]) < SAME_PLACE && abs(a[2] - b[2]) < SAME_PLACE

    fun samePlace(a: List<Float>, b: List<Float>): Boolean =
        a.size == b.size && a.zip(b).all { (x, y) -> abs(x - y) < SAME_PLACE }

    private const val SAME_PLACE = 0.002f
}
