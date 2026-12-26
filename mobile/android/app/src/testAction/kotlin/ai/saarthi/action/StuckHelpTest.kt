package ai.saarthi.action

import ai.saarthi.mode.CapturedScreen
import ai.saarthi.mode.ModeHost
import ai.saarthi.voice.GuideMic
import android.accessibilityservice.AccessibilityService
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class StuckHelpTest {
    private val events = mutableListOf<String>()
    private val sched = ManualScheduler()
    private var press: () -> Unit = {}
    private var talk: () -> Unit = {}

    private val host = object : ModeHost {
        override val service: AccessibilityService get() = error("not used")
        override val language = "en"

        override fun speak(text: String, language: String) = Unit

        override fun stopSpeaking() {
            events += "silence"
        }

        override fun captureScreen(): CapturedScreen? = null

        override fun startGuidedReplay(stepsJson: String, language: String, userRequest: String) = Unit
    }

    private val mic = object : GuideMic {
        var done: ((String?) -> Unit)? = null

        override fun listen(language: String, noSpeechTimeoutMs: Long, done: (String?) -> Unit) {
            this.done = done
        }

        override fun stop() {
            events += "mic off"
        }
    }

    private val view = object : StuckHelpView {
        override fun showHelp(label: String, talk: String, onHelp: () -> Unit, onTalk: () -> Unit) {
            events += "button $label"
            press = onHelp
            this@StuckHelpTest.talk = onTalk
        }

        override fun hideHelp() {
            events += "hidden"
        }

        override fun say(line: String) {
            events += "say $line"
        }
    }

    private val help = StuckHelp(view, "en", { events += "another way" }, { events += "steer $it" }, { events += "stop" }) { onHeard, onUnread ->
        AnswerMic(host, "en", sched, mic, { false }, onListening = { events += "listening $it" }, onHeard, onUnread)
    }

    private fun says(words: String?) {
        talk()
        mic.done!!(words)
        sched.advance(1)
    }

    @Test
    fun `the button is named in the sentence and gives another way`() {
        help.offer("Tap Bluetooth.")
        assertEquals("button I can't find it", events[0])
        assertEquals("say Tap Bluetooth. Take your time. If you cannot do it, press \"I can't find it\".", events[1])
        press()
        assertEquals("another way", events.last())
    }

    @Test
    fun `what the user says goes to the server with the request for another way`() {
        help.offer("")
        says(" there is no such button ")
        assertEquals(listOf("steer there is no such button", "another way"), events.takeLast(2))
    }

    @Test
    fun `stop ends the task and silence changes nothing`() {
        help.offer("")
        says(null)
        assertTrue(events.none { it.startsWith("steer") || it == "another way" || it == "stop" })
        says("stop")
        assertEquals("stop", events.last())
    }

    @Test
    fun `speech that could not be read is told and the button stays`() {
        help.offer("")
        says("")
        assertEquals("say I could not understand that. Please press \"Talk\" and say it again.", events.last())
        assertTrue("hidden" !in events)
    }

    @Test
    fun `an answer after the step is over means nothing`() {
        help.offer("")
        talk()
        help.close()
        mic.done!!("stop")
        sched.advance(1)
        assertEquals(listOf("mic off", "listening false", "hidden"), events.takeLast(3))
    }
}
