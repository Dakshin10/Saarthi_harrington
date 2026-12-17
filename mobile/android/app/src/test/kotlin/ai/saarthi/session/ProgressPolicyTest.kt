package ai.saarthi.session

import ai.saarthi.session.ProgressPolicy.Progress
import ai.saarthi.session.ProgressPolicy.Voice
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** §23.3/23.4: a changed screen is not a wrong screen by default; Gemini's fresh reading decides. Pure. */
class ProgressPolicyTest {
    private val r = ProgressPolicy.Reading("screenA", step = 2, progress = Progress.EXPECTED_PROGRESS, atMs = 10_000L)

    @Test fun readingAppliesOnlyToItsScreenStepAndAge() {
        assertEquals(Progress.EXPECTED_PROGRESS, ProgressPolicy.current(r, "screenA", 2, 10_500L))
        assertNull("another screen", ProgressPolicy.current(r, "screenB", 2, 10_500L))
        assertNull("another step", ProgressPolicy.current(r, "screenA", 3, 10_500L))
        assertNull("too old", ProgressPolicy.current(r, "screenA", 2, 10_000L + ProgressPolicy.MAX_AGE_MS + 1))
        assertNull("clock went back", ProgressPolicy.current(r, "screenA", 2, 9_000L))
        assertNull(ProgressPolicy.current(null, "screenA", 2, 10_500L))
    }

    @Test fun progressRouteAndGoalSuppressTheGoBackLine() {
        for (p in listOf(
            Progress.SAME_STEP, Progress.ACTION_IN_PROGRESS, Progress.EXPECTED_PROGRESS, Progress.GOAL_ACHIEVED,
            Progress.ALTERNATE_VALID_ROUTE, Progress.NEEDS_GUIDANCE, Progress.NEEDS_CLARIFICATION,
        )) {
            assertEquals(p.name, Voice.SUPPRESS, ProgressPolicy.wrongScreenVoice(p, analysisInFlight = false))
            assertEquals(p.name, Voice.SUPPRESS, ProgressPolicy.wrongScreenVoice(p, analysisInFlight = true))
        }
    }

    @Test fun localGuidanceSpeaksWhenGeminiDidNotJudgeTheScreen() {
        assertEquals(Voice.SPEAK, ProgressPolicy.wrongScreenVoice(null, analysisInFlight = false))
        assertEquals(Voice.SPEAK, ProgressPolicy.wrongScreenVoice(Progress.RECOVERABLE_ERROR, false))
        assertEquals(Voice.SPEAK, ProgressPolicy.wrongScreenVoice(Progress.BLOCKED_BY_PRIVACY, false))
    }

    @Test fun localGuidanceWaitsWhileGeminiLooks() {
        assertEquals(Voice.DEFER, ProgressPolicy.wrongScreenVoice(null, analysisInFlight = true))
        assertEquals(Voice.DEFER, ProgressPolicy.wrongScreenVoice(Progress.RECOVERABLE_ERROR, analysisInFlight = true))
    }

    @Test fun typingWaitsBeforeTheNextAnalysis() {
        assertEquals(ProgressPolicy.SETTLE_MS, ProgressPolicy.quietAfterMs(Progress.ACTION_IN_PROGRESS))
        for (p in Progress.entries - Progress.ACTION_IN_PROGRESS) assertEquals(0L, ProgressPolicy.quietAfterMs(p))
        assertEquals(0L, ProgressPolicy.quietAfterMs(null))
    }

    @Test fun parseIsStrict() {
        assertEquals(Progress.GOAL_ACHIEVED, Progress.parse("GOAL_ACHIEVED"))
        assertNull(Progress.parse("goal_achieved"))
        assertNull(Progress.parse(null))
    }
}
