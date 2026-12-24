package ai.saarthi.resolve

/**
 * Target-not-found escalation ladder (Guidance Engine v2, Phase 8). Each call to [next] climbs
 * one rung, skipping rungs that do not apply, and stops at the first that might work.
 * [reset] when the target is found or the step changes.
 */
class EscalationLadder {

    enum class Rung { RESETTLE, SCROLL_HINT, OVERFLOW_MENU, REPLAN, VISION, HONEST_FAILURE }

    data class Context(
        val hasScrollableContainer: Boolean,
        /** True once the container cannot scroll further in either direction. */
        val scrollExhausted: Boolean,
        val hasOverflowMenu: Boolean,
        val replanAvailable: Boolean,
        val visionEnabled: Boolean,
        val sensitiveScreen: Boolean,
    )

    var current: Rung? = null
        private set

    fun next(ctx: Context): Rung {
        val order = Rung.values()
        val startIdx = current?.let { order.indexOf(it) } ?: -1
        // Scroll hint stays active (re-resolved on each scroll) until the list is exhausted.
        if (current == Rung.SCROLL_HINT && ctx.hasScrollableContainer && !ctx.scrollExhausted) return Rung.SCROLL_HINT
        for (i in (startIdx + 1) until order.size) {
            val rung = order[i]
            if (applies(rung, ctx)) {
                current = rung
                return rung
            }
        }
        current = Rung.HONEST_FAILURE
        return Rung.HONEST_FAILURE
    }

    fun reset() {
        current = null
    }

    private fun applies(rung: Rung, ctx: Context): Boolean = when (rung) {
        Rung.RESETTLE -> true
        Rung.SCROLL_HINT -> ctx.hasScrollableContainer && !ctx.scrollExhausted
        Rung.OVERFLOW_MENU -> ctx.hasOverflowMenu
        Rung.REPLAN -> ctx.replanAvailable
        Rung.VISION -> ctx.visionEnabled && !ctx.sensitiveScreen
        Rung.HONEST_FAILURE -> true
    }
}

/**
 * Scroll-hint direction for "target below the fold" (rows 15/16): follows the recipe's
 * `scroll_hint`, reverses when the container reports it cannot scroll further that way, and
 * flags overshoot when the target was visible and then left the viewport in the hint direction.
 */
class ScrollHintState {
    enum class Dir { UP, DOWN }

    var direction: Dir = Dir.DOWN
        private set
    var reversed: Boolean = false
        private set
    private var targetSeenWhileScrolling = false
    private var lastPostScrollHash: String? = null
    private var scrollLoopStopped = false

    /** The user was asked to scroll and has not yet. A still screen must not count as a finished list. */
    var waitingForScroll: Boolean = false
        private set

    fun onHintShown() {
        waitingForScroll = true
    }

    fun onUserScrolled() {
        waitingForScroll = false
    }

    fun start(hint: ai.saarthi.net.model.ScrollHint) {
        direction = if (hint == ai.saarthi.net.model.ScrollHint.UP) Dir.UP else Dir.DOWN
        reversed = false
        targetSeenWhileScrolling = false
        lastPostScrollHash = null
        scrollLoopStopped = false
        waitingForScroll = false
    }

    /** Records a post-scroll content hash and returns true when unchanged screen repeats -> loop stopped. */
    fun onScreenAfterScroll(screenHash: String): Boolean {
        if (screenHash.isBlank()) return false
        if (lastPostScrollHash == screenHash) {
            scrollLoopStopped = true
            reversed = true
            return true
        }
        lastPostScrollHash = screenHash
        return false
    }

    companion object {
        /** A scrolling area smaller than this is a carousel or a chip row, not the page's list. */
        private const val MIN_LIST_AREA = 0.4f

        /**
         * Whether the page can still scroll down and up; null when nothing on it scrolls. Samsung
         * puts the list inside a second scrolling container that reaches its end first, so any
         * large container that can still move counts.
         */
        fun reach(nodes: List<ai.saarthi.screen.SnapNode>): Pair<Boolean, Boolean>? {
            val scrolling = nodes.filter { it.scrollable }
            val lists = scrolling.filter { n ->
                val b = n.boundsNorm
                b.size == 4 && (b[2] - b[0]) * (b[3] - b[1]) >= MIN_LIST_AREA
            }.ifEmpty { scrolling }
            if (lists.isEmpty()) return null
            return lists.any { it.canScrollForward } to lists.any { it.canScrollBackward }
        }

        fun computeScrollHash(nodes: List<ai.saarthi.screen.SnapNode>): String =
            nodes.filter { it.visible }
                .take(40)
                .joinToString("|") { n ->
                    val top = if (n.boundsNorm.size >= 2) "%.2f".format(n.boundsNorm[1]) else ""
                    val lbl = (n.text ?: n.desc ?: "").take(24)
                    "$lbl@$top"
                }
    }

    /** Returns true when the direction flipped (end of list reached). */
    fun onContainer(canScrollForward: Boolean, canScrollBackward: Boolean): Boolean {
        val blocked = (direction == Dir.DOWN && !canScrollForward) || (direction == Dir.UP && !canScrollBackward)
        if (blocked && !reversed) {
            direction = if (direction == Dir.DOWN) Dir.UP else Dir.DOWN
            reversed = true
            return true
        }
        return false
    }

    fun onTargetVisible() {
        targetSeenWhileScrolling = true
    }

    /** Target had been visible and is now gone: the user overshot. Reverse and say "back a little". */
    fun onTargetLost(): Boolean {
        if (!targetSeenWhileScrolling) return false
        targetSeenWhileScrolling = false
        direction = if (direction == Dir.DOWN) Dir.UP else Dir.DOWN
        return true
    }

    val exhausted: Boolean get() = reversed || scrollLoopStopped
}
