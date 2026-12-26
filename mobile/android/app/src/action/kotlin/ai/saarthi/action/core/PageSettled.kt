package ai.saarthi.action.core

/**
 * Has the page finished changing after a step? A page is looked at until two looks in a row are
 * alike, so that a quick page is not waited for and a slow one is not read half drawn.
 */
object PageSettled {
    const val FIRST_LOOK_MS = 300L
    const val NEXT_LOOK_MS = 200L

    /** A press that has shown nothing yet may still open something. */
    const val NO_CHANGE_MS = 900L

    /** Pages that never rest (adverts, videos) are read after this long. */
    const val LIMIT_MS = 1_900L
    private const val ALIKE = 0.9f

    /** [before] is the page the step was done on, when the step should change it. */
    fun ready(last: SnapshotView?, now: SnapshotView, before: SnapshotView?, sinceMs: Long): Boolean {
        if (sinceMs >= LIMIT_MS) return true
        if (last == null || !alike(last, now)) return false
        val words = now.elements.any { it.visible && it.label.isNotEmpty() }
        val changed = before == null || !same(before, now)
        return words && (changed || sinceMs >= NO_CHANGE_MS)
    }

    private fun shown(v: SnapshotView) = v.elements.filter { it.visible }.map { Triple(it.label, it.checked, (it.boundsNorm[1] * 100).toInt()) }.toSet()

    private fun same(a: SnapshotView, b: SnapshotView) = a.packageName == b.packageName && shown(a) == shown(b)

    /** A changing banner or a clock does not keep the page waiting. */
    private fun alike(a: SnapshotView, b: SnapshotView): Boolean {
        if (a.packageName != b.packageName) return false
        val old = shown(a)
        val new = shown(b)
        val most = maxOf(old.size, new.size)
        return most == 0 || old.count { it in new } >= most * ALIKE
    }
}
