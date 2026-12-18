package ai.saarthi.action.core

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

    private fun same(a: ViewElement, b: ViewElement): Boolean =
        a.role == b.role && a.label.equals(b.label, ignoreCase = true)
}
