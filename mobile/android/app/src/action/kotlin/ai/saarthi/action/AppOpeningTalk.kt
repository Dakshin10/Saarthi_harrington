package ai.saarthi.action

import ai.saarthi.action.core.AppOpening
import ai.saarthi.action.core.AppOpeningText
import ai.saarthi.action.core.AppOpeningText.Line
import ai.saarthi.action.core.AppOpeningView
import ai.saarthi.action.core.AppOpeningWords
import ai.saarthi.action.core.OpeningAnswer
import ai.saarthi.action.core.SwipeWay
import ai.saarthi.mode.ModeHost
import ai.saarthi.voice.GuideMic
import android.os.Handler

/**
 * What the user sees, hears and says while an app is to be opened. The microphone opens only after
 * a question was read out, for [ANSWER_MS], or when the user taps the microphone button. What is
 * heard is matched on the phone against a few phrases and dropped.
 */
internal class AppOpeningTalk(
    private val host: ModeHost,
    private val overlay: ActionOverlay,
    private val language: String,
    private val main: Handler,
    private val mic: GuideMic,
    private val stopRun: () -> Unit,
) : AppOpeningView {
    /** Set right after both are built: each needs the other. */
    var opening: AppOpening? = null

    private var app = ""

    /** Grows with every line and every answer: an older recording or wait then means nothing. */
    private var turn = 0
    private var listening = false

    private fun text(line: Line) = AppOpeningText.get(line, language, app)

    override fun tell(line: Line, app: String, helpButton: Boolean) {
        this.app = app
        quiet()
        val said = text(line)
        overlay.showRun(said)
        if (helpButton) overlay.showHelp(text(Line.CANT_FIND), text(Line.TALK), onHelp = { say(OpeningAnswer.STUCK) }, onTalk = ::tapToTalk) else overlay.hideHelp()
        host.speak(said, language)
    }

    override fun ring(boundsNorm: List<Float>) = overlay.showGuideRing(boundsNorm)

    override fun arrow(way: SwipeWay) = overlay.showArrow(way)

    override fun clearMarks() {
        overlay.hideRing()
        overlay.hideArrow()
    }

    override fun ask(line: Line, app: String) {
        this.app = app
        quiet()
        val question = text(line)
        val options = if (line == Line.NOT_INSTALLED) listOf(text(Line.YES), text(Line.NO)) else listOf(text(Line.YES_OPEN), text(Line.NO_SHOW))
        overlay.askDuringRun(question, options) { i -> say(if (i == 0) OpeningAnswer.YES else OpeningAnswer.NO) }
        host.speak(question, language)
        if (host.mayListenAfterQuestion()) listenAfterSpeech(++turn, waitedMs = 0)
    }

    override fun closeQuestion() {
        quiet()
        overlay.closeQuestion()
    }

    override fun ended() {
        quiet()
        overlay.hideHelp()
    }

    /** Off at once: the run was stopped, or it ended. */
    fun quiet() {
        turn++
        if (listening) mic.stop()
        setListening(false)
    }

    private fun say(answer: OpeningAnswer) {
        quiet()
        host.stopSpeaking()
        opening?.answer(answer)
    }

    // --- the microphone ---------------------------------------------------------------------

    /** Never listens while Saarthi speaks: it would hear its own question. */
    private fun listenAfterSpeech(myTurn: Int, waitedMs: Long) {
        main.postDelayed({
            if (myTurn != turn) return@postDelayed
            val waited = waitedMs + POLL_MS
            when {
                waited > SPEECH_LIMIT_MS -> Unit
                waited < SPEECH_START_MS || host.isSpeaking() -> listenAfterSpeech(myTurn, waited)
                else -> listen(ANSWER_MS)
            }
        }, POLL_MS)
    }

    private fun tapToTalk() {
        if (listening) {
            quiet()
            return
        }
        host.stopSpeaking()
        listen(ANSWER_MS)
    }

    private fun listen(noSpeechMs: Long) {
        val myTurn = ++turn
        setListening(true)
        mic.listen(language, noSpeechMs) { heard ->
            main.post {
                if (myTurn != turn) return@post
                setListening(false)
                val answer = heard?.let { AppOpeningWords.of(it, app) } ?: return@post
                if (answer == OpeningAnswer.STOP) stopRun() else say(answer)
            }
        }
    }

    private fun setListening(on: Boolean) {
        if (on == listening) return
        listening = on
        overlay.showListening(on, text(Line.LISTENING))
    }

    private companion object {
        const val ANSWER_MS = 5_000L
        const val POLL_MS = 100L

        /** Speech needs a moment before the phone reports it. */
        const val SPEECH_START_MS = 400L
        const val SPEECH_LIMIT_MS = 15_000L
    }
}
