package ai.saarthi.voice

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The mic after a mid-guide answer and after a finished guide. */
class GuideVoiceFollowUpTest {
    private class FakeMic : GuideMic {
        var opened = 0
        private var pending: ((String?) -> Unit)? = null
        override fun listen(language: String, noSpeechTimeoutMs: Long, done: (String?) -> Unit) {
            opened++
            pending = done
        }
        override fun stop() = Unit

        fun hear(text: String?) {
            val done = checkNotNull(pending) { "the mic is closed" }
            pending = null
            done(text)
        }
    }

    private class FakeHost : GuideVoiceController.GuideHost {
        val spoken = mutableListOf<String>()
        val opened = mutableListOf<String>()
        val switched = mutableListOf<String>()
        var repeated = 0
        var media = false
        var keepListening = true
        var speaking = false
        var answer: GuideVoiceController.AskReply? = GuideVoiceController.AskReply("It is the green one.", resume = true)

        override val language = "en"
        override fun guideActive() = true
        override fun sessionId(): String? = "s1"
        override fun stepIndex(): Int? = 0
        override fun handleControl(text: String) = false
        override fun speak(text: String, deviceOnly: Boolean) { spoken += text }
        override fun recognizeOnDevice(language: String, done: (String?) -> Unit) = done(null)
        override fun isSpeaking() = speaking
        override fun stopSpeaking() { speaking = false }
        override fun repeatStep() { repeated++ }
        override fun isMediaPlaying() = media
        override fun keepListeningAfterQuestion() = keepListening
        override fun setListening(listening: Boolean) = Unit
        override fun switchTask(request: String) { switched += request }
        override fun openApp(request: String) { opened += request }
        override suspend fun ask(sessionId: String, question: String, language: String, stepIndex: Int?) = answer
    }

    private val host = FakeHost()
    private val mic = FakeMic()
    private val timers = ArrayDeque<() -> Unit>()
    private var medicine: Map<*, *>? = null
    private val voice = GuideVoiceController(
        host = host,
        mic = mic,
        later = { _, run -> timers += run },
        scope = CoroutineScope(Dispatchers.Unconfined),
        speechStartGraceMs = 0,
        medRoute = { _, _ -> medicine },
    )

    /** Runs timers until speech has ended and nothing is waiting. */
    private fun settle() {
        var guard = 0
        while (timers.isNotEmpty() && guard++ < 100) timers.removeFirst()()
        assertTrue("timers never stopped", guard < 100)
    }

    private fun hear(text: String?) {
        mic.hear(text)
        settle()
    }

    private fun askOnce() {
        voice.onTalkTapped()
        hear("what is this button?")
    }

    @Test
    fun `after an answer the mic opens once, silence says the step again`() {
        askOnce()
        assertEquals(listOf("It is the green one."), host.spoken)
        assertEquals("tap, then the follow-up window", 2, mic.opened)
        assertEquals("the step waits for the window", 0, host.repeated)
        hear(null)
        assertEquals(1, host.repeated)
        assertEquals(2, mic.opened)
    }

    @Test
    fun `a follow-up question is answered too`() {
        askOnce()
        hear("why is it green?")
        assertEquals(2, host.spoken.size)
        hear(null)
        assertEquals(1, host.repeated)
    }

    @Test
    fun `unreadable speech in the window still says the step again`() {
        askOnce()
        hear("")
        assertEquals(1, host.repeated)
    }

    @Test
    fun `with keep listening off, or music on, the step is repeated at once`() {
        host.keepListening = false
        askOnce()
        assertEquals(1, mic.opened)
        assertEquals(1, host.repeated)
        host.keepListening = true
        host.media = true
        askOnce()
        assertEquals(2, mic.opened)
        assertEquals(2, host.repeated)
    }

    @Test
    fun `a finished guide asks for more and waits for the celebration line`() {
        host.speaking = true
        voice.onGuideCompleted()
        repeat(5) { timers.removeFirst()() }
        assertTrue("never talk over the celebration", host.spoken.isEmpty())
        assertTrue(voice.busyAfterGuide)
        host.speaking = false
        settle()
        assertEquals(listOf(GuideVoiceLines.anythingElse("en")), host.spoken)
        assertEquals(1, mic.opened)
        assertTrue("the celebration timer must wait", voice.busyAfterGuide)
    }

    @Test
    fun `silence or no after the guide ends quietly`() {
        for (answer in listOf(null, "no", "No, thank you.", "போதும்", "बस")) {
            voice.reset()
            host.spoken.clear()
            voice.onGuideCompleted()
            settle()
            hear(answer)
            assertEquals("$answer", 1, host.spoken.size)
            assertFalse("$answer", voice.busyAfterGuide)
        }
        assertEquals("a finished guide has no step to repeat", 0, host.repeated)
        assertTrue(host.switched.isEmpty() && host.opened.isEmpty())
    }

    @Test
    fun `a new request after the guide opens the app with it`() {
        voice.onGuideCompleted()
        settle()
        hear("now call my son")
        assertEquals(listOf("now call my son"), host.switched)
    }

    @Test
    fun `a bare yes asks what it is`() {
        voice.onGuideCompleted()
        settle()
        hear("yes")
        assertEquals(GuideVoiceLines.whatNext("en"), host.spoken.last())
        hear("open YouTube")
        assertEquals(listOf("open YouTube"), host.switched)
    }

    @Test
    fun `does not ask when the setting is off or music plays`() {
        host.keepListening = false
        voice.onGuideCompleted()
        settle()
        host.keepListening = true
        host.media = true
        voice.onGuideCompleted()
        settle()
        assertTrue(host.spoken.isEmpty())
        assertEquals(0, mic.opened)
        assertFalse(voice.busyAfterGuide)
    }

    @Test
    fun `a secret said after the guide gets the warning and goes nowhere`() {
        voice.onGuideCompleted()
        settle()
        hear("my OTP is 4821")
        assertTrue(host.switched.isEmpty() && host.opened.isEmpty())
        assertEquals(2, host.spoken.size)
        assertEquals(0, host.repeated)
    }

    @Test
    fun `a red flag after the guide clears the celebration and opens the app`() {
        voice.onGuideCompleted()
        settle()
        medicine = mapOf("kind" to "red_flag", "text" to "Call for help?")
        hear("I have chest pain")
        assertEquals(listOf("I have chest pain"), host.switched)
    }

    @Test
    fun `words that arrive after the guide was stopped are ignored`() {
        voice.onGuideCompleted()
        settle()
        voice.reset()
        hear("open YouTube")
        assertTrue(host.switched.isEmpty() && host.opened.isEmpty())
    }
}
