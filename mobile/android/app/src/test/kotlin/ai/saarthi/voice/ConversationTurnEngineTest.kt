package ai.saarthi.voice

import ai.saarthi.voice.ConversationTurnEngine.State
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ConversationTurnEngineTest {
    private class FakeEffects : ConversationTurnEngine.Effects {
        val log = mutableListOf<String>()
        override fun startListening(noSpeechTimeoutMs: Long) { log += "listen:$noSpeechTimeoutMs" }
        override fun stopListening() { log += "stopListen" }
        override fun stopSpeaking() { log += "stopSpeak" }
        override fun sayNotUnderstood() { log += "notUnderstood" }
    }

    private fun engine(media: Boolean = false, keep: Boolean = true): Pair<ConversationTurnEngine, FakeEffects> {
        val fx = FakeEffects()
        return ConversationTurnEngine(fx, mediaPlaying = { media }, keepListeningAfterQuestion = { keep }) to fx
    }

    @Test
    fun `tap listens, transcript thinks, reply speaks, plain reply goes idle`() {
        val (e, fx) = engine()
        e.onTap()
        assertEquals(State.LISTENING, e.state.value)
        assertEquals("listen:${ConversationTurnEngine.TAP_NO_SPEECH_TIMEOUT_MS}", fx.log.last())
        e.onHeard()
        assertEquals(State.THINKING, e.state.value)
        e.onReplyStarted()
        assertEquals(State.SPEAKING, e.state.value)
        e.onReplyFinished(expectsAnswer = false)
        assertEquals(State.IDLE, e.state.value)
        assertEquals(1, fx.log.count { it.startsWith("listen") })
    }

    @Test
    fun `a question opens the five second answer window`() {
        val (e, fx) = engine()
        e.onTap(); e.onHeard(); e.onReplyStarted()
        e.onReplyFinished(expectsAnswer = true)
        assertEquals(State.ANSWER_WINDOW, e.state.value)
        assertEquals("listen:${ConversationTurnEngine.ANSWER_WINDOW_MS}", fx.log.last())
        e.onSpeechStarted()
        assertEquals(State.LISTENING, e.state.value)
    }

    @Test
    fun `silence in the answer window ends quietly and is not a failure`() {
        val (e, fx) = engine()
        repeat(3) {
            e.onReplyStarted()
            e.onReplyFinished(expectsAnswer = true)
            e.onNothingHeard()
            assertEquals(State.IDLE, e.state.value)
        }
        assertTrue("notUnderstood" !in fx.log)
    }

    @Test
    fun `no answer window while media plays or when the setting is off`() {
        for ((media, keep) in listOf(true to true, false to false)) {
            val (e, fx) = engine(media = media, keep = keep)
            e.onReplyStarted()
            e.onReplyFinished(expectsAnswer = true)
            assertEquals(State.IDLE, e.state.value)
            assertTrue(fx.log.none { it.startsWith("listen") })
        }
    }

    @Test
    fun `tap while speaking stops the voice before listening`() {
        val (e, fx) = engine()
        e.onReplyStarted()
        e.onTap()
        assertEquals(listOf("stopSpeak", "listen:${ConversationTurnEngine.TAP_NO_SPEECH_TIMEOUT_MS}"), fx.log)
        assertEquals(State.LISTENING, e.state.value)
    }

    @Test
    fun `barge-in while speaking stops the voice and listens`() {
        val (e, fx) = engine()
        e.onReplyStarted()
        e.onSpeechStarted()
        assertEquals(State.LISTENING, e.state.value)
        assertEquals("stopSpeak", fx.log.first())
    }

    @Test
    fun `second tap while listening stops listening`() {
        val (e, fx) = engine()
        e.onTap()
        e.onTap()
        assertEquals(State.IDLE, e.state.value)
        assertEquals("stopListen", fx.log.last())
    }

    @Test
    fun `two misunderstood turns in a row point to the buttons once`() {
        val (e, fx) = engine()
        e.onTap(); e.onHeard(); e.onNotUnderstood()
        assertTrue("notUnderstood" !in fx.log)
        e.onTap(); e.onNothingHeard()
        assertEquals(1, fx.log.count { it == "notUnderstood" })
        assertEquals(State.IDLE, e.state.value)
    }

    @Test
    fun `an understood turn resets the failure count`() {
        val (e, fx) = engine()
        e.onTap(); e.onHeard(); e.onNotUnderstood()
        e.onTap(); e.onHeard(); e.onUnderstood(); e.onReplyStarted(); e.onReplyFinished(false)
        e.onTap(); e.onHeard(); e.onNotUnderstood()
        assertTrue("notUnderstood" !in fx.log)
    }

    @Test
    fun `reset stops whatever is running`() {
        val (e, fx) = engine()
        e.onTap()
        e.reset()
        assertEquals(State.IDLE, e.state.value)
        assertEquals("stopListen", fx.log.last())
    }
}
