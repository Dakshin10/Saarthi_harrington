package ai.saarthi.action

import ai.saarthi.action.core.Scheduler
import ai.saarthi.mode.ModeHost
import ai.saarthi.voice.GuideMic

/**
 * Hears the answer to an open question at the end of a run. It opens after the question was read
 * out, never while Saarthi speaks, or when the user taps "Talk".
 */
internal class AnswerMic(
    private val host: ModeHost,
    private val language: String,
    private val scheduler: Scheduler,
    private val mic: GuideMic,
    private val speaking: () -> Boolean,
    private val onListening: (Boolean) -> Unit,
    private val onHeard: (String) -> Unit,
    /** Something was said, and neither the server nor the phone could read it. */
    private val onUnread: () -> Unit = {},
) {
    /** Grows with every start and stop: an older recording or wait then means nothing. */
    private var turn = 0
    private var listening = false

    fun openAfterQuestion() {
        if (host.mayListenAfterQuestion()) waitForSilence(++turn, waitedMs = 0)
    }

    fun toggle() {
        if (listening) {
            quiet()
            return
        }
        host.stopSpeaking()
        listen()
    }

    fun quiet() {
        turn++
        if (listening) mic.stop()
        show(false)
    }

    private fun waitForSilence(myTurn: Int, waitedMs: Long) {
        scheduler.post(POLL_MS) {
            if (myTurn != turn) return@post
            val waited = waitedMs + POLL_MS
            when {
                waited > SPEECH_LIMIT_MS -> Unit
                waited < SPEECH_START_MS || speaking() -> waitForSilence(myTurn, waited)
                else -> listen()
            }
        }
    }

    private fun listen() {
        val myTurn = ++turn
        show(true)
        mic.listen(language, ANSWER_MS) { heard ->
            scheduler.post(0) {
                if (myTurn != turn) return@post
                show(false)
                when {
                    heard == null -> Unit // nothing was said
                    heard.isBlank() -> onUnread()
                    else -> onHeard(heard.trim())
                }
            }
        }
    }

    private fun show(on: Boolean) {
        if (on == listening) return
        listening = on
        onListening(on)
    }

    private companion object {
        const val ANSWER_MS = 7_000L
        const val POLL_MS = 100L

        /** Fetching the voice takes a moment before the phone reports speech. */
        const val SPEECH_START_MS = 1_500L
        const val SPEECH_LIMIT_MS = 15_000L
    }
}
