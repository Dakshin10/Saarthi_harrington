package ai.saarthi.action

import ai.saarthi.action.core.ActDone
import ai.saarthi.action.core.OverlayText
import ai.saarthi.action.core.RunEnding
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

/** The last line of a run is never a question that the user has no way to answer. */
class RunEndingTest {
    private val failed = "I could not finish this. Shall I guide you instead?"

    private fun done(outcome: String, line: String, chips: List<String> = emptyList()) =
        ActDone("r", outcome, line, line, null, teachBackAvailable = false, chips = chips)

    private fun end(d: ActDone, guided: Boolean = false, canHear: Boolean = true) = RunEnding.of(d, guided, canHear, "en")

    @Test
    fun aFailedRunOffersTheGuideWithButtons() {
        assertEquals(RunEnding.OfferGuide(failed), end(done("failed", failed)))
    }

    @Test
    fun aFailureThatAsksNothingIsOnlySaid() {
        val line = "The screen is not changing. I stopped so you can check."
        assertEquals(RunEnding.Say(line), end(done("failed", line)))
    }

    @Test
    fun aQuestionWithoutOptionsIsAnsweredByVoice() {
        val line = "What should the message say?"
        assertEquals(RunEnding.AskAloud(line), end(done("ask_user", line)))
        assertEquals(RunEnding.AskAloud(line), end(done("ask_user", line), guided = true))
    }

    @Test
    fun withoutAMicrophoneThereIsNoQuestion() {
        val ending = end(done("ask_user", "What should the message say?"), canHear = false)
        assertEquals(RunEnding.Say(OverlayText.get(OverlayText.Key.ASK_AGAIN, "en")), ending)
        for (language in listOf("en", "ta", "ta_mixed", "hi", "kn", "te", "ml")) {
            assertFalse(OverlayText.get(OverlayText.Key.ASK_AGAIN, language).endsWith("?"))
        }
    }

    @Test
    fun theOptionsOfTheServerStayButtons() {
        val d = done("ask_user", "Which Ravi?", listOf("Ravi A", "Ravi B"))
        assertEquals(RunEnding.Choose("Which Ravi?", listOf("Ravi A", "Ravi B")), end(d))
    }

    @Test
    fun aStatementIsNotAnsweredByVoice() {
        assertEquals(RunEnding.Say("I do not see Ravi in the list."), end(done("ask_user", "I do not see Ravi in the list.")))
        assertEquals(RunEnding.Say("Done."), end(done("done", "Done.")))
    }
}
