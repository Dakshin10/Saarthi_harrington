package ai.saarthi.session

/**
 * Progress-aware guidance (master prompt §23.3): the user's goal survives screen changes. A new
 * screen is evidence about progress, not a failure by default.
 *
 * Gemini labels each analysed observation with where it leaves the task. This object decides, from
 * that label, what the recipe navigator's local "wrong screen" logic may still say. It is pure and
 * keeps no state; the accessibility service stores one [Reading] per analysed screen.
 *
 * Rules:
 * - A reading applies only to the screen (and step) it was made on, and only for [MAX_AGE_MS].
 * - While Gemini is analysing the current screen, local wrong-screen speech waits ([Voice.DEFER]).
 * - When Gemini read the current screen as progress, a valid route, typing in progress, the goal, or
 *   gave its own next step, the local "this is a different screen, go back" line is not spoken
 *   ([Voice.SUPPRESS]); Gemini's validated guidance drives the step.
 * - With no reading, an error, or a private screen (Gemini never saw it), local guidance carries on.
 * - Typing, a keyboard, a dialog or loading: wait [SETTLE_MS] before analysing again, so Saarthi does
 *   not talk over the user or pay for every keystroke. The settled screen is still analysed.
 */
object ProgressPolicy {
    enum class Progress {
        SAME_STEP,
        ACTION_IN_PROGRESS,
        EXPECTED_PROGRESS,
        GOAL_ACHIEVED,
        ALTERNATE_VALID_ROUTE,
        NEEDS_GUIDANCE,
        NEEDS_CLARIFICATION,
        BLOCKED_BY_PRIVACY,
        RECOVERABLE_ERROR,
        ;

        companion object {
            fun parse(s: String?): Progress? = entries.firstOrNull { it.name == s }
        }
    }

    /** Gemini's label for one analysed screen. [screenKey] identifies the screen, not the frame. */
    data class Reading(val screenKey: String, val step: Int, val progress: Progress, val atMs: Long)

    enum class Voice { SPEAK, SUPPRESS, DEFER }

    const val SETTLE_MS = 2_500L
    const val MAX_AGE_MS = 60_000L

    /** Labels that mean Gemini did not see or could not judge the screen: local guidance decides. */
    private val NOT_JUDGED = setOf(Progress.BLOCKED_BY_PRIVACY, Progress.RECOVERABLE_ERROR)

    /** The label for the screen now showing, or null when the reading is for another screen or too old. */
    fun current(r: Reading?, screenKey: String, step: Int, nowMs: Long): Progress? =
        r?.takeIf { it.screenKey == screenKey && it.step == step && nowMs - it.atMs in 0..MAX_AGE_MS }?.progress

    /** May the local navigator say "this is a different screen / go back / I can't find it" now? */
    fun wrongScreenVoice(current: Progress?, analysisInFlight: Boolean): Voice = when {
        current != null && current !in NOT_JUDGED -> Voice.SUPPRESS
        analysisInFlight -> Voice.DEFER
        else -> Voice.SPEAK
    }

    /** How long to wait before analysing again after this label (0 = analyse the next screen at once). */
    fun quietAfterMs(p: Progress?): Long = if (p == Progress.ACTION_IN_PROGRESS) SETTLE_MS else 0L

    /** Is the reply's label one that must never be spoken over (the user is typing or the screen is loading)? */
    fun isQuiet(p: Progress?): Boolean = p == Progress.ACTION_IN_PROGRESS
}
