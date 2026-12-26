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

    /**
     * The same question for a step that needs no "yes": only its own control must be as it was. A
     * busy page changes its banners and hints all the time, and that does not move the control.
     */
    fun sameTarget(planned: SnapshotView, fresh: SnapshotView, elementId: String?, nowMs: Long): Boolean {
        if (nowMs - planned.capturedAtMs !in 0..MAX_PLAN_AGE_MS) return false
        if (fresh.sensitive || planned.packageName != fresh.packageName) return false
        val target = planned.element(elementId) ?: return elementId == null
        val found = reidentify(target, fresh, planned) ?: return false
        return found.role == target.role && samePlace(found.boundsNorm, target.boundsNorm)
    }

    /** A text field, or a box whose parts say that it searches. Its hint ("Try 'Pizza'") may change. */
    fun isSearchBox(el: ViewElement, view: SnapshotView): Boolean =
        el.isEditable || view.elements.any {
            it.visible && samePlace(it.boundsNorm, el.boundsNorm) && SEARCH.containsMatchIn(it.label)
        }

    private fun shown(view: SnapshotView) =
        view.elements.filter { it.visible }.map { listOf(it.role, it.label, it.checked, it.boundsNorm) }

    /**
     * The planned element on a fresh capture: the same id with the same label and role, or else
     * the only element with that label and role. Null when it is gone or ambiguous. With [plannedOn],
     * the page it was planned on, a search box in the same place is found by any hint. That place
     * goes before a label: "mobiles" was the hint of a search box, and also the name of a category.
     */
    fun reidentify(planned: ViewElement, fresh: SnapshotView, plannedOn: SnapshotView? = null): ViewElement? =
        plannedOn?.let { withNewHint(planned, it, fresh) } ?: byLabel(planned, fresh) ?: plannedOn?.takeIf { isSearchBox(planned, it) }?.let {
            fresh.elements.firstOrNull { e ->
                e.visible && e.role == planned.role && samePlace(e.boundsNorm, planned.boundsNorm) && isSearchBox(e, fresh)
            }
        }

    /**
     * Flipkart's search box shows "shoes", then "laptops", and nothing says that it searches. It is
     * a wide flat box at the top, outside any list, that kept its place while the page around it
     * stayed the same. A row of a list is never found this way: another one may have come there.
     */
    private fun withNewHint(planned: ViewElement, plannedOn: SnapshotView, fresh: SnapshotView): ViewElement? {
        if (!looksLikeSearchBox(planned) || planned.label.isEmpty() || plannedOn.packageName != fresh.packageName) return null
        val now = fresh.elements.firstOrNull {
            it.visible && it.role == planned.role && looksLikeSearchBox(it) && samePlace(it.boundsNorm, planned.boundsNorm)
        }
        if (now == null || now.label.isEmpty() || now.label.equals(planned.label, ignoreCase = true)) return null
        val around = labelled(plannedOn).filterNot { samePlace(it.boundsNorm, planned.boundsNorm) }
        val here = labelled(fresh)
        val kept = around.count { a -> here.any { it.label == a.label && samePlace(it.boundsNorm, a.boundsNorm) } }
        return now.takeIf { around.isNotEmpty() && kept >= around.size * SAME_PAGE }
    }

    private fun labelled(view: SnapshotView) = view.elements.filter { it.visible && it.label.isNotEmpty() }

    private fun looksLikeSearchBox(el: ViewElement): Boolean {
        val (left, top, right, bottom) = el.boundsNorm.takeIf { it.size == 4 } ?: return false
        return (el.clickable || el.isEditable) && !el.inList &&
            right - left >= WIDE && bottom - top <= FLAT && bottom <= UPPER_PART
    }

    private fun byLabel(planned: ViewElement, fresh: SnapshotView): ViewElement? {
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

    private val SEARCH = Regex("""\bsearch\b|खोज|தேட""", RegexOption.IGNORE_CASE)
    private const val SAME_PLACE = 0.002f
    private const val WIDE = 0.4f
    private const val FLAT = 0.08f
    private const val UPPER_PART = 0.3f

    /** Share of the page that has to be as it was. The rest are banners that change by themselves. */
    private const val SAME_PAGE = 0.6f
}
