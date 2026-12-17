package ai.saarthi.voice

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Turn-taking for spoken conversation: listen, think, speak, then (only after a question) keep
 * the mic ready for a short answer window. Pure Kotlin so JVM tests drive it; the Android glue
 * performs the [Effects].
 *
 * Rules (SPEECH_CONVERSATION_PROMPT, step 1):
 * - The mic opens only on a tap or in the answer window after a reply that asks something.
 * - Never listen while Saarthi speaks: a tap while speaking stops the voice first.
 * - No answer window while media plays, or when "Keep listening after Saarthi asks" is off.
 * - Two misunderstood turns in a row: say so once, point to the buttons, go idle.
 */
class ConversationTurnEngine(
    private val effects: Effects,
    private val mediaPlaying: () -> Boolean,
    private val keepListeningAfterQuestion: () -> Boolean,
) {
    enum class State { IDLE, LISTENING, THINKING, SPEAKING, ANSWER_WINDOW }

    /** What the engine asks the platform to do. All calls come on the caller's thread. */
    interface Effects {
        /** Open the mic once; [noSpeechTimeoutMs] ends the turn when nobody starts speaking. */
        fun startListening(noSpeechTimeoutMs: Long)
        fun stopListening()
        fun stopSpeaking()
        /** Say the "didn't catch that, you can use the buttons" line. */
        fun sayNotUnderstood()
    }

    private val _state = MutableStateFlow(State.IDLE)
    val state: StateFlow<State> = _state.asStateFlow()

    private var misunderstood = 0

    /** Mic / Talk button. Speaking: stop and listen. Listening: stop. Otherwise: listen. */
    fun onTap() {
        when (_state.value) {
            State.SPEAKING -> {
                effects.stopSpeaking()
                listen(TAP_NO_SPEECH_TIMEOUT_MS)
            }
            State.LISTENING, State.ANSWER_WINDOW -> {
                effects.stopListening()
                _state.value = State.IDLE
            }
            State.IDLE -> listen(TAP_NO_SPEECH_TIMEOUT_MS)
            State.THINKING -> Unit
        }
    }

    /** The user started speaking (barge-in while Saarthi talks, or speech inside the answer window). */
    fun onSpeechStarted() {
        when (_state.value) {
            State.SPEAKING -> {
                effects.stopSpeaking()
                listen(TAP_NO_SPEECH_TIMEOUT_MS)
            }
            State.ANSWER_WINDOW -> _state.value = State.LISTENING
            else -> Unit
        }
    }

    /** A transcript arrived; the caller now routes it. */
    fun onHeard() {
        if (_state.value == State.LISTENING || _state.value == State.ANSWER_WINDOW) {
            _state.value = State.THINKING
        }
    }

    /** The listening turn ended with no speech. Silence in the answer window is not a failure. */
    fun onNothingHeard() {
        val wasWindow = _state.value == State.ANSWER_WINDOW
        if (_state.value != State.LISTENING && !wasWindow) return
        _state.value = State.IDLE
        if (!wasWindow) noteMisunderstood()
    }

    /** The transcript could not be understood (empty, or no route took it). */
    fun onNotUnderstood() {
        _state.value = State.IDLE
        noteMisunderstood()
    }

    /** A route handled the transcript. */
    fun onUnderstood() {
        misunderstood = 0
    }

    fun onReplyStarted() {
        _state.value = State.SPEAKING
    }

    /**
     * Saarthi finished speaking. [expectsAnswer]: the reply asked the user something, so the
     * answer window may open (never after plain step instructions).
     */
    fun onReplyFinished(expectsAnswer: Boolean) {
        if (_state.value != State.SPEAKING && _state.value != State.THINKING) return
        if (expectsAnswer && keepListeningAfterQuestion() && !mediaPlaying()) {
            _state.value = State.ANSWER_WINDOW
            effects.startListening(ANSWER_WINDOW_MS)
        } else {
            _state.value = State.IDLE
        }
    }

    /** Guide stopped, app left, or an error: back to idle without speaking. */
    fun reset() {
        if (_state.value == State.LISTENING || _state.value == State.ANSWER_WINDOW) effects.stopListening()
        if (_state.value == State.SPEAKING) effects.stopSpeaking()
        _state.value = State.IDLE
        misunderstood = 0
    }

    private fun listen(timeoutMs: Long) {
        _state.value = State.LISTENING
        effects.startListening(timeoutMs)
    }

    private fun noteMisunderstood() {
        misunderstood++
        if (misunderstood >= MAX_MISUNDERSTOOD) {
            misunderstood = 0
            effects.sayNotUnderstood()
        }
    }

    companion object {
        /** How long the mic stays ready after Saarthi asks a question. */
        const val ANSWER_WINDOW_MS = 5_000L

        /** After a tap the user gets the recorder's normal wait for speech to start. */
        const val TAP_NO_SPEECH_TIMEOUT_MS = 7_000L

        const val MAX_MISUNDERSTOOD = 2
    }
}
