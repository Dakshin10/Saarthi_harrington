package ai.saarthi.action

import ai.saarthi.action.core.ActionExecutor
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.Scheduler
import ai.saarthi.action.core.ViewElement
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AvoidOverlayExecutorTest {
    private val sent = mutableListOf<String>()
    private val answers = mutableListOf<Outcome>()
    private val queued = mutableListOf<() -> Unit>()
    private var moves = 0

    private val hands = object : ActionExecutor by FakeActionExecutor() {
        override val screenWidth = 1000
        override val screenHeight = 2000
        override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) { sent += "tap"; done(Outcome.DONE) }
        override fun slide(slider: ViewElement, up: Boolean, done: (Outcome) -> Unit) { sent += "slide"; done(Outcome.DONE) }
        override fun releaseAll() { sent += "release" }
    }
    private val clock = object : Scheduler {
        override fun nowMs() = 0L
        override fun post(delayMs: Long, block: () -> Unit): () -> Unit { queued += block; return { queued -= block } }
    }

    /** Saarthi's window covers the right end of the screen between y 900 and 1000. */
    private val window = object : MovableOverlay {
        override fun covers(x: Float, y: Float) = moves == 0 && x > 800 && y in 900f..1000f
        override fun moveAside() { moves++ }
    }
    private val executor = AvoidOverlayExecutor(hands, { window }, clock)
    private val row = el("e1", "Brightness").copy(boundsNorm = listOf(0f, 0.40f, 1f, 0.50f))

    @Test
    fun aSliderIsClearedWhereverItsHandleMayStand() {
        executor.slide(row, up = true) { answers += it }

        assertEquals(1, moves)
        assertTrue(sent.isEmpty())
        queued.toList().forEach { it() }
        assertEquals(listOf("slide"), sent)
    }

    @Test
    fun stopWhileTheWindowMovesSendsNothing() {
        executor.tap(900f, 950f) { answers += it }
        executor.releaseAll()
        queued.toList().forEach { it() }

        assertEquals(listOf("release"), sent)
        assertEquals(listOf(Outcome.REFUSED), answers)
    }
}
