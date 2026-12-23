package ai.saarthi.perception

/**
 * State-aware guidance on the phone: Gemini's reading of the screen (desired state, observed state, outcome)
 * combined with the accessibility tree's own checked state for the same control.
 *
 * Rules (pure, unit-tested):
 * - Saarthi never asks the user to tap a switch that is already in the state they asked for. A tap would
 *   turn it back.
 * - When Gemini and accessibility disagree about ON/OFF, the state is UNKNOWN: nothing is highlighted and
 *   nothing is marked done.
 * - "Done" is never shown on Gemini's word alone. An ON/OFF goal needs the wanted state from Gemini and the
 *   same checked state from accessibility. Any other goal (a search, a page) needs the GOAL_ACHIEVED label and
 *   at least [MIN_GOAL_EVIDENCE] distinct signs here, and the caller must confirm it with the phone's own goal
 *   check. An unconfirmed "it is already done" is not spoken either.
 * - While the user types or the screen loads (ACTION_IN_PROGRESS), nothing is said.
 * - A question about the screen ("what is this icon?") is answered in words, never with a tap.
 * - A gesture (open Quick Settings, scroll, go back) or a clarifying question has no box: only words.
 *
 * The gate never acts on the phone. It decides what the overlay may show and what the guide may say.
 */
object VisualStateGate {
    const val ON = "ON"
    const val OFF = "OFF"
    const val UNKNOWN = "UNKNOWN"
    const val ALREADY_SATISFIED = "ALREADY_SATISFIED"
    const val VERIFIED_COMPLETE = "VERIFIED_COMPLETE"
    private val STATEFUL_TYPES = setOf("toggle", "checkbox")
    const val GOAL_ACHIEVED = "GOAL_ACHIEVED"
    const val ACTION_IN_PROGRESS = "ACTION_IN_PROGRESS"
    const val MIN_GOAL_EVIDENCE = 2
    private val INFORM_REASONS = setOf(
        "gesture_required", "needs_clarification", "control_unavailable", "model_blocked", "explanation",
    )

    sealed interface Decision {
        /** The proposed target may be highlighted (it still goes through fusion and the validators). */
        data object Highlight : Decision

        /**
         * Gemini saw the goal met; [verifiedAfterAction] = the user just made it so. [deviceAgrees] = the control
         * itself reports the wanted state; when false the caller needs the phone's goal check to confirm.
         */
        data class Satisfied(
            val text: String?,
            val verifiedAfterAction: Boolean,
            val evidence: List<String>,
            val deviceAgrees: Boolean,
        ) : Decision

        /** Words only, no box: a gesture to make, a question to ask, or why the control cannot be used. */
        data class Inform(val text: String, val reason: String, val nextAction: String) : Decision

        /** Nothing to show from vision for this observation; local guidance carries on. */
        data class Suppress(val reason: String) : Decision

        /**
         * Gemini could not read this screen and no other provider may stand in (Gemini-only demo path).
         * Any vision ring is cleared; the user hears once that the screen could not be checked and can
         * tap Repeat to try again or Stop to end. Never a guess, never an old box.
         */
        data class Unavailable(val reason: String) : Decision
    }

    /** Spoken once per step for [Decision.Unavailable]. Indic lines: NEEDS NATIVE REVIEW. */
    fun unavailableSpeech(language: String): String = when (language.lowercase()) {
        "ta", "ta_mixed" -> "Ippo screen-a paarkka mudiyala. Marubadi muyarchikka \"மீண்டும்\" thodunga, illa \"முடி\" thodunga."
        "hi" -> "अभी स्क्रीन देख नहीं पाया। फिर से कोशिश के लिए \"दोहराएँ\" दबाएँ, या \"बंद\" दबाएँ।"
        "kn" -> "ಈಗ ಪರದೆಯನ್ನು ನೋಡಲು ಆಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಲು \"ಮತ್ತೆ\" ಒತ್ತಿ, ಅಥವಾ \"ನಿಲ್ಲಿಸಿ\" ಒತ್ತಿ."
        "te" -> "ఇప్పుడు స్క్రీన్‌ను చూడలేకపోయాను. మళ్ళీ ప్రయత్నించడానికి \"మళ్ళీ\" నొక్కండి, లేదా \"ఆపు\" నొక్కండి."
        "ml" -> "ഇപ്പോൾ സ്ക്രീൻ നോക്കാൻ കഴിഞ്ഞില്ല. വീണ്ടും ശ്രമിക്കാൻ \"വീണ്ടും\" അമർത്തുക, അല്ലെങ്കിൽ \"നിർത്തുക\" അമർത്തുക."
        else -> "I couldn't check your screen just now. Tap Repeat to try again, or Stop to end."
    }

    fun deviceState(checked: Boolean?): String? = checked?.let { if (it) ON else OFF }

    /**
     * [deviceChecked] is the accessibility checked state of the device control under Gemini's target (or under
     * the control it read for an "already satisfied" reply); null when there is none or it is not checkable.
     */
    fun decide(reply: VisionGroundReply, deviceChecked: Boolean?): Decision {
        val desired = reply.desiredState
        val binary = desired == ON || desired == OFF
        val device = deviceState(deviceChecked)
        val seen = reply.stateAssessment?.observedState ?: UNKNOWN
        val seenKnown = seen == ON || seen == OFF
        // Gemini was called but could not read the screen: no state, no target, say so.
        if (reply.status == "analysis_failed" && !reply.fallbackAllowed) return Decision.Unavailable(reply.reason)
        // Two sources, two answers: the state is unknown. Never highlight, never complete.
        if (binary && device != null && seenKnown && device != seen) return Decision.Suppress("state_conflict")

        if (reply.taskComplete && (reply.outcome == ALREADY_SATISFIED || reply.outcome == VERIFIED_COMPLETE)) {
            if (!binary) {
                // A search, a page or a size: done only with named proof on this screen.
                val signs = reply.goalEvidence.map { it.trim().lowercase() }.filter { it.isNotEmpty() }.distinct()
                if (reply.progress == GOAL_ACHIEVED && signs.size >= MIN_GOAL_EVIDENCE) {
                    return Decision.Satisfied(
                        reply.instruction,
                        verifiedAfterAction = reply.outcome == VERIFIED_COMPLETE,
                        evidence = reply.goalEvidence,
                        deviceAgrees = false,
                    )
                }
                // Not proven: completion stays with the local verifier.
                return Decision.Suppress("satisfied_unconfirmed")
            }
            if (seen != desired || device != desired) return Decision.Suppress("state_unverified")
            return Decision.Satisfied(
                reply.instruction,
                verifiedAfterAction = reply.outcome == VERIFIED_COMPLETE,
                evidence = reply.stateAssessment?.evidence.orEmpty(),
                deviceAgrees = true,
            )
        }

        if ((reply.status == "target_found" && reply.target?.actionable != false) || reply.status == "ambiguous") {
            val stateful = reply.stateAssessment?.targetHoldsState == true ||
                reply.target?.elementType in STATEFUL_TYPES
            if (binary && stateful) {
                if (device == desired || seen == desired) return Decision.Suppress("tap_would_reverse_state")
                // Neither source can tell which way the switch is: a tap might turn it the wrong way.
                if (device == null && !seenKnown) return Decision.Suppress("state_unknown")
            }
            return Decision.Highlight
        }

        // The user is typing, a keyboard or dialog is up, or the screen is loading: do not talk over them.
        if (reply.progress == ACTION_IN_PROGRESS) return Decision.Suppress("action_in_progress")
        if (reply.reason in INFORM_REASONS) {
            val text = reply.instruction
            return if (text.isNullOrBlank()) Decision.Suppress(reply.reason) else Decision.Inform(text, reply.reason, reply.nextAction)
        }
        return Decision.Suppress(reply.reason)
    }

    /** After fusion: the device control actually chosen must not already be in the wanted state. */
    fun tapWouldReverse(reply: VisionGroundReply, deviceChecked: Boolean?): Boolean {
        val desired = reply.desiredState
        return (desired == ON || desired == OFF) && deviceState(deviceChecked) == desired
    }
}
