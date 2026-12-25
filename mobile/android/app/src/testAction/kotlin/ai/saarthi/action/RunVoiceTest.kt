package ai.saarthi.action

import ai.saarthi.action.core.RunVoice
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** One line at a time: nothing the user is listening to is cut off. */
class RunVoiceTest {
    private val clock = ManualScheduler()
    private val spoken = mutableListOf<String>()
    private var speaking = false
    private val voice = RunVoice(clock, { speaking }) { line ->
        spoken += line
        speaking = true
    }

    @Test
    fun aLineIsSpokenAtOnceWhenItIsQuiet() {
        voice.say("Opening Gmail")
        assertEquals(listOf("Opening Gmail"), spoken)
    }

    @Test
    fun aNewLineWaitsOnlyUntilTheOldOneEnds() {
        voice.moment("One moment")
        voice.say("Tap Compose")
        clock.advance(500)
        assertEquals(listOf("One moment"), spoken)
        speaking = false
        clock.advance(RunVoice.POLL_MS)
        assertEquals(listOf("One moment", "Tap Compose"), spoken)
    }

    @Test
    fun onlyTheNewestWaitingLineIsSpoken() {
        voice.say("One")
        voice.say("Two")
        voice.say("Three")
        speaking = false
        clock.advance(1_000)
        assertEquals(listOf("One", "Three"), spoken)
    }

    @Test
    fun oneMomentNeverTalksOverOrAfterAnotherLine() {
        voice.say("Opening Gmail")
        voice.moment("One moment")
        speaking = false
        clock.advance(1_000)
        assertEquals(listOf("Opening Gmail"), spoken)
    }

    @Test
    fun theVoiceIsBusyWhileALineWaits() {
        voice.say("One")
        voice.say("Two")
        speaking = false
        assertTrue(voice.busy)
        clock.advance(RunVoice.POLL_MS)
        assertTrue(voice.busy)
        speaking = false
        assertFalse(voice.busy)
    }

    @Test
    fun aLineThatIsStillBeingFetchedIsNotReplaced() {
        voice.say("One")
        speaking = false // nothing is heard yet
        voice.say("Two")
        clock.advance(400)
        assertEquals(listOf("One"), spoken)
        speaking = true
        clock.advance(200)
        speaking = false
        clock.advance(200)
        assertEquals(listOf("One", "Two"), spoken)
    }

    @Test
    fun oneMomentThatIsNotHeardYetGivesWay() {
        voice.moment("One moment")
        speaking = false
        voice.say("Tap Compose")
        assertEquals(listOf("One moment", "Tap Compose"), spoken)
    }

    @Test
    fun nothingIsSaidAfterTheVoiceIsCleared() {
        voice.say("One")
        voice.say("Two")
        voice.clear()
        speaking = false
        clock.advance(1_000)
        assertEquals(listOf("One"), spoken)
    }
}
