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
    /** A snapshot older than this is never used to plan or to check a step. */
    const val MAX_AGE_MS = 5_000L

    fun isStale(view: SnapshotView, nowMs: Long): Boolean =
        nowMs - view.capturedAtMs > MAX_AGE_MS || nowMs < view.capturedAtMs

    /**
     * The planned element on a fresh capture: the same id with the same label and role, or else
     * the only element with that label and role. Null when it is gone or ambiguous.
     */
    fun reidentify(planned: ViewElement, fresh: SnapshotView): ViewElement? {
        val sameId = fresh.element(planned.id)
        if (sameId != null && sameId.visible && same(planned, sameId)) return sameId
        if (planned.label.isEmpty()) return null // an unlabeled element cannot be found again safely
        val matches = fresh.elements.filter { it.visible && same(planned, it) }
        return matches.singleOrNull()
    }

    /** Without a label only the place tells two elements apart: ids shift when a popup opens. */
    private fun same(a: ViewElement, b: ViewElement): Boolean =
        a.role == b.role && a.label.equals(b.label, ignoreCase = true) &&
            (a.label.isNotEmpty() || samePlace(a.boundsNorm, b.boundsNorm))

    fun samePlace(a: List<Float>, b: List<Float>): Boolean =
        a.size == b.size && a.zip(b).all { (x, y) -> abs(x - y) < SAME_PLACE }

    private const val SAME_PLACE = 0.002f
}
