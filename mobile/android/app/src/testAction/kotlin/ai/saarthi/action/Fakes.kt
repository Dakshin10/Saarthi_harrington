package ai.saarthi.action

import ai.saarthi.action.core.ActDone
import ai.saarthi.action.core.ActionExecutor
import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.ActionUi
import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.ConfirmPrompt
import ai.saarthi.action.core.ConfirmPrompter
import ai.saarthi.action.core.IntentLauncher
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.Scheduler
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.ViewElement

/**
 * Executor that records every input. By default it answers DONE at once; set [outcomes] to
 * script answers, or [hold] to keep callbacks pending (to test timeouts and Stop).
 */
class FakeActionExecutor(
    override val screenWidth: Int = 1080,
    override val screenHeight: Int = 2400,
) : ActionExecutor {
    val calls = mutableListOf<String>()
    val outcomes = ArrayDeque<Outcome>()
    var hold = false
    var controllable = true
    var inSaarthi = false

    override fun userIsInSaarthi() = inSaarthi
    var released = 0
    val pending = mutableListOf<(Outcome) -> Unit>()
    override var reason: String? = null
    var slider: Float? = null
    var scrollable = true

    override fun sliderValue(slider: ViewElement) = this.slider

    override fun canScroll(down: Boolean) = scrollable

    var typed: String? = null

    override fun textBeforeCursor(length: Int) = typed?.takeLast(length)

    override fun slide(slider: ViewElement, up: Boolean, done: (Outcome) -> Unit) = answer("slide(${slider.label},$up)", done)

    private fun answer(call: String, done: (Outcome) -> Unit) {
        calls += call
        if (hold) pending += done else done(outcomes.removeFirstOrNull() ?: Outcome.DONE)
    }

    /** Lets a test change the phone between two looks. */
    var onControlAsked: () -> Unit = {}

    override fun canControl(): Boolean {
        onControlAsked()
        return controllable && !androidAsks
    }

    /** A permission window of Android is in front. */
    var androidAsks = false

    override fun userMustAnswer() = androidAsks

    /** A notification lies over everything. */
    var covered = false

    override fun coveredAt(x: Float, y: Float) = covered

    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) = answer("tap(${x.toInt()},${y.toInt()})", done)

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) = answer("long(${x.toInt()},${y.toInt()})", done)

    override fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, done: (Outcome) -> Unit) =
        answer("swipe(${y1.toInt()}->${y2.toInt()})", done)

    override fun typeText(text: String, done: (Outcome) -> Unit) = answer("type($text)", done)

    override fun key(key: ActionKey, done: (Outcome) -> Unit) = answer("key($key)", done)

    override fun globalBack(done: (Outcome) -> Unit) = answer("back", done)

    override fun globalHome(done: (Outcome) -> Unit) = answer("home", done)

    override fun releaseAll() {
        released++
    }
}

/** Deterministic time: tasks run only when the test advances the clock. */
class ManualScheduler(var now: Long = 1_000L) : Scheduler {
    private class Task(val at: Long, val block: () -> Unit, var cancelled: Boolean = false)

    private val tasks = mutableListOf<Task>()

    override fun nowMs() = now

    override fun post(delayMs: Long, block: () -> Unit): () -> Unit {
        val t = Task(now + delayMs, block)
        tasks += t
        return { t.cancelled = true }
    }

    fun advance(ms: Long) {
        val end = now + ms
        while (true) {
            val next = tasks.filter { !it.cancelled && it.at <= end }.minByOrNull { it.at } ?: break
            tasks.remove(next)
            now = maxOf(now, next.at)
            next.block()
        }
        now = end
    }

    /** Runs everything that is due, now and later (but not past [limitMs] from now). */
    fun drain(limitMs: Long = 25_000L) = advance(limitMs)
}

class RecordingUi : ActionUi {
    val events = mutableListOf<String>()

    override fun acting(caption: String, speech: String) {
        events += "acting:$caption"
    }

    override fun ripple(x: Float, y: Float) {
        events += "ripple"
    }

    override fun done(done: ActDone) {
        events += "done:${done.outcome}"
    }

    override fun userAnswers() {
        events += "user_answers"
    }

    override fun waiting() {
        events += "waiting"
    }

    override fun stillWaiting() {
        events += "still_waiting"
    }

    override fun willAsk() {
        events += "willAsk"
    }

    override fun confirmed() {
        events += "confirmed"
    }

    override fun stopped(speech: String) {
        events += "stopped:$speech"
    }

    override fun failed(reasonCode: String) {
        events += "failed:$reasonCode"
    }
}

/** A confirm card answered by the test. */
class ScriptedPrompter(var answer: ConfirmAnswer? = null, var throwOnAsk: Boolean = false) : ConfirmPrompter {
    val asked = mutableListOf<ConfirmPrompt>()
    var dismissed = 0
    var last: ((ConfirmAnswer) -> Unit)? = null

    override fun ask(prompt: ConfirmPrompt, answer: (ConfirmAnswer) -> Unit) {
        if (throwOnAsk) throw IllegalStateException("overlay permission missing")
        asked += prompt
        last = answer
        this.answer?.let(answer)
    }

    override fun dismiss() {
        dismissed++
    }
}

class RecordingLauncher(var ok: Boolean = true) : IntentLauncher {
    val opened = mutableListOf<String>()

    override fun openApp(packageName: String): Boolean {
        opened += "app:$packageName"
        return ok
    }

    override fun openIntent(spec: Map<String, Any?>): Boolean {
        opened += "intent:${spec["kind"]}"
        return ok
    }
}

fun el(
    id: String,
    label: String?,
    role: String = "button",
    row: Int = 0,
    clickable: Boolean = true,
    ancestor: String? = null,
): ViewElement = ViewElement(
    id = id,
    role = role,
    text = label,
    desc = null,
    clickable = clickable,
    visible = true,
    boundsNorm = listOf(0.1f, 0.2f + 0.1f * row, 0.9f, 0.28f + 0.1f * row),
    clickableAncestorId = ancestor,
)

fun view(id: String, pkg: String, vararg elements: ViewElement, at: Long = 1_000L, sensitive: Boolean = false) =
    SnapshotView(
        snapshotId = id,
        packageName = pkg,
        elements = elements.toList(),
        screenWidth = 1080,
        screenHeight = 2400,
        capturedAtMs = at,
        sensitive = sensitive,
        sensitiveReason = if (sensitive) "payment" else null,
    )
