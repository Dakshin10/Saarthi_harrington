package ai.saarthi.voice

import ai.saarthi.overlay.GuidedStrings
import ai.saarthi.safety.ScamGuard
import android.os.Handler
import android.os.Looper
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

/**
 * The Talk button during a guide (SPEECH_CONVERSATION_PROMPT, step 2): record one utterance,
 * route it ([UtteranceRouter]), answer by voice, then say the current step again.
 * Guide-only: nothing here taps or acts for the user. Medicine questions are answered on the
 * phone. The mic opens only on a tap, or for 5 s after Saarthi asked or answered something.
 * After a finished guide it asks once "Anything else?" ([onGuideCompleted]).
 * All public calls and callbacks run on the main thread.
 */
class GuideVoiceController(
    private val host: GuideHost,
    private val mic: GuideMic = RecorderGuideMic(),
    private val later: (delayMs: Long, run: () -> Unit) -> Unit = onMainThread(),
    private val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Main),
    private val speechStartGraceMs: Long = SPEAK_START_GRACE_MS,
    private val medRoute: (text: String, lang: String) -> Map<*, *>?,
) {
    /** What the accessibility service provides. Kept small so the service does not grow. */
    interface GuideHost {
        val language: String
        fun guideActive(): Boolean
        fun sessionId(): String?
        fun stepIndex(): Int?
        /** Runs a guide control phrase ("repeat", "where is it?"); false when it is not one. */
        fun handleControl(text: String): Boolean
        /** [deviceOnly]: the phone's own voice, never a cloud voice (medicine lines). */
        fun speak(text: String, deviceOnly: Boolean)
        /** One utterance through the phone's own recogniser (medicine follow-ups); null when silent. */
        fun recognizeOnDevice(language: String, done: (String?) -> Unit)
        fun isSpeaking(): Boolean
        fun stopSpeaking()
        /** Says the current step again (after an answer). */
        fun repeatStep()
        fun isMediaPlaying(): Boolean
        fun keepListeningAfterQuestion(): Boolean
        fun setListening(listening: Boolean)
        /** Ends this guide and its session; the app opens with [request] as a new conversation. */
        fun switchTask(request: String)
        /** Opens the app with [request] without ending the guide (red flags, requests outside a guide). */
        fun openApp(request: String)
        suspend fun ask(sessionId: String, question: String, language: String, stepIndex: Int?): AskReply?
    }

    data class AskReply(val text: String, val resume: Boolean)

    private var pendingSwitch: String? = null
    private var medFollowUpOpen = false
    private var lastMed: Map<*, *>? = null

    /** The open answer window follows an answer: say the step again if nothing more is asked. */
    private var repeatStepAfterWindow = false

    /** The goal was verified: there is no step to go back to. */
    private var guideDone = false

    /** Raised by [reset], so words recorded for an ended guide are dropped. */
    private var micTurn = 0

    /** Raised per spoken line, so only the latest one is waited for. */
    private var speechTurn = 0

    private val engine = ConversationTurnEngine(
        effects = object : ConversationTurnEngine.Effects {
            override fun startListening(noSpeechTimeoutMs: Long) = record(noSpeechTimeoutMs)
            override fun stopListening() = mic.stop()
            override fun stopSpeaking() = host.stopSpeaking()
            override fun sayNotUnderstood() = reply(GuideVoiceLines.notUnderstood(host.language), expectsAnswer = false, resumeStep = true)
        },
        mediaPlaying = host::isMediaPlaying,
        keepListeningAfterQuestion = host::keepListeningAfterQuestion,
    )

    private val router = UtteranceRouter(
        isSafetyRisk = { t -> ScamGuard.assessText(t, host.language).triggered || GuideVoiceLines.SECRET.containsMatchIn(t) },
        isMedicine = { t ->
            lastMed = runCatching { medRoute(t, host.language) }.getOrNull()
            lastMed?.get("kind")?.let { it != "none" } ?: false
        },
    )

    fun onTalkTapped() = engine.onTap()

    /** Talking with the user after the guide: the celebration must not close yet. */
    val busyAfterGuide: Boolean
        get() = guideDone && engine.state.value != ConversationTurnEngine.State.IDLE

    /**
     * The goal was verified and the celebration line is being spoken: ask once "Anything else?".
     * Not for an unverified end or a sensitive screen (the caller checks), nor while media plays
     * or with "Keep the conversation going" off.
     */
    fun onGuideCompleted() {
        guideDone = true
        repeatStepAfterWindow = false
        when (engine.state.value) {
            // The user is already talking: their words are handled as usual.
            ConversationTurnEngine.State.LISTENING,
            ConversationTurnEngine.State.ANSWER_WINDOW,
            ConversationTurnEngine.State.THINKING,
            -> return
            ConversationTurnEngine.State.IDLE, ConversationTurnEngine.State.SPEAKING -> Unit
        }
        pendingSwitch = null
        medFollowUpOpen = false
        engine.onReplyStarted()
        whenQuiet {
            if (host.keepListeningAfterQuestion() && !host.isMediaPlaying()) {
                reply(GuideVoiceLines.anythingElse(host.language), expectsAnswer = true, resumeStep = false)
            } else {
                engine.onReplyFinished(expectsAnswer = false)
            }
        }
    }

    /** Guide ended, restarted or was paused: close the mic and forget any open question. */
    fun reset() {
        engine.reset()
        micTurn++
        speechTurn++
        repeatStepAfterWindow = false
        guideDone = false
        pendingSwitch = null
        medFollowUpOpen = false
        host.setListening(false)
    }

    fun destroy() {
        reset()
        scope.cancel()
    }

    private fun record(noSpeechTimeoutMs: Long) {
        val lang = host.language
        val turn = ++micTurn
        val done: (String?) -> Unit = { text ->
            later(0) {
                if (turn == micTurn) {
                    host.setListening(false)
                    onTranscript(text)
                }
            }
        }
        host.stopSpeaking()
        host.setListening(true)
        // Medicine speech never goes to cloud speech-to-text.
        if (medFollowUpOpen) host.recognizeOnDevice(lang, done) else mic.listen(lang, noSpeechTimeoutMs, done)
    }

    /** null: nothing was said; blank: speech that could not be read. */
    private fun onTranscript(text: String?) {
        val repeatStep = repeatStepAfterWindow
        repeatStepAfterWindow = false
        when {
            text == null -> {
                medFollowUpOpen = false
                engine.onNothingHeard()
                if (repeatStep) repeatStepIfIdle()
            }
            text.isBlank() -> {
                engine.onNotUnderstood()
                if (repeatStep) repeatStepIfIdle()
            }
            else -> {
                engine.onHeard()
                handle(text)
            }
        }
    }

    private fun stepToRepeat() = host.guideActive() && !guideDone

    private fun repeatStepIfIdle() {
        if (stepToRepeat() && engine.state.value == ConversationTurnEngine.State.IDLE) host.repeatStep()
    }

    private fun handle(text: String) {
        val lang = host.language
        pendingSwitch?.let { request ->
            pendingSwitch = null
            when (ControlGrammar.match(text)) {
                ControlGrammar.Command.YES -> {
                    engine.onUnderstood()
                    engine.reset()
                    host.switchTask(request)
                    return
                }
                ControlGrammar.Command.NO -> {
                    engine.onUnderstood()
                    reply(GuideVoiceLines.continuing(lang), expectsAnswer = false, resumeStep = true)
                    return
                }
                else -> Unit
            }
        }
        if (medFollowUpOpen) {
            medFollowUpOpen = false
            lastMed = runCatching { medRoute(text, lang) }.getOrNull()
            if (lastMed?.get("kind")?.let { it != "none" } == true) return answerMedicine(text)
        }
        when (router.route(text, guideActive = stepToRepeat())) {
            UtteranceRouter.Route.Empty -> engine.onNotUnderstood()
            UtteranceRouter.Route.Safety -> {
                engine.onUnderstood()
                val alert = ScamGuard.assessText(text, lang)
                reply(if (alert.triggered) alert.speechText else GuideVoiceLines.secretWarning(lang), expectsAnswer = false, resumeStep = false)
            }
            UtteranceRouter.Route.Medicine -> answerMedicine(text)
            is UtteranceRouter.Route.Control -> {
                engine.onUnderstood()
                engine.onReplyStarted()
                if (!host.handleControl(text)) host.repeatStep()
                engine.onReplyFinished(expectsAnswer = false)
            }
            UtteranceRouter.Route.TaskSwitch -> {
                engine.onUnderstood()
                pendingSwitch = text
                reply(GuideVoiceLines.confirmSwitch(lang), expectsAnswer = true, resumeStep = false)
            }
            UtteranceRouter.Route.AskDuringGuide -> ask(text)
            UtteranceRouter.Route.NewRequest -> {
                engine.onUnderstood()
                if (guideDone) answerAfterGuide(text) else openAppWith(text)
            }
        }
    }

    private fun answerAfterGuide(text: String) {
        when (AfterGuideAnswer.of(text)) {
            AfterGuideAnswer.END -> engine.reset()
            AfterGuideAnswer.YES -> reply(GuideVoiceLines.whatNext(host.language), expectsAnswer = true, resumeStep = false)
            AfterGuideAnswer.REQUEST -> openAppWith(text)
        }
    }

    /** After a finished guide the celebration has to go first, or it would cover the app. */
    private fun openAppWith(text: String) {
        engine.reset()
        if (guideDone) host.switchTask(text) else host.openApp(text)
    }

    private fun answerMedicine(text: String) {
        val med = lastMed ?: return engine.onNotUnderstood()
        engine.onUnderstood()
        if (med["kind"] == "red_flag") {
            // The red-flag question needs its Call buttons: the app shows them (Flutter med intercept).
            openAppWith(text)
            return
        }
        val expects = med["expectsAnswer"] == true
        medFollowUpOpen = expects
        reply((med["text"] as? String).orEmpty(), expectsAnswer = expects, resumeStep = !expects, deviceOnly = true)
    }

    private fun ask(question: String) {
        val lang = host.language
        val sessionId = host.sessionId()
        if (sessionId == null) {
            engine.onUnderstood()
            reply(GuideVoiceLines.askFallback(lang), expectsAnswer = false, resumeStep = true)
            return
        }
        scope.launch {
            val answer = runCatching { host.ask(sessionId, question, lang, host.stepIndex()) }.getOrNull()
            engine.onUnderstood()
            if (answer == null) {
                reply(GuideVoiceLines.askFallback(lang), expectsAnswer = false, resumeStep = true)
            } else {
                // One short window for a follow-up question, then the step again.
                reply(answer.text, expectsAnswer = answer.resume, resumeStep = answer.resume)
            }
        }
    }

    /** Speaks [text]; when done, opens the answer window or says the step again. */
    private fun reply(text: String, expectsAnswer: Boolean, resumeStep: Boolean, deviceOnly: Boolean = false) {
        engine.onReplyStarted()
        if (text.isBlank()) {
            engine.onReplyFinished(expectsAnswer = false)
            return
        }
        host.speak(text, deviceOnly)
        whenQuiet {
            engine.onReplyFinished(expectsAnswer)
            if (!resumeStep) return@whenQuiet
            if (engine.state.value == ConversationTurnEngine.State.ANSWER_WINDOW) {
                repeatStepAfterWindow = true
            } else {
                repeatStepIfIdle()
            }
        }
    }

    /** Runs [then] once Saarthi's voice has ended, unless the user interrupted it. */
    private fun whenQuiet(then: () -> Unit) {
        val turn = ++speechTurn
        val startedAt = System.currentTimeMillis()
        fun poll() {
            if (turn != speechTurn || engine.state.value != ConversationTurnEngine.State.SPEAKING) return
            val elapsed = System.currentTimeMillis() - startedAt
            if ((elapsed < speechStartGraceMs || host.isSpeaking()) && elapsed < SPEAK_MAX_MS) {
                later(SPEAK_POLL_MS, ::poll)
            } else {
                then()
            }
        }
        later(SPEAK_POLL_MS, ::poll)
    }

    private companion object {
        const val SPEAK_POLL_MS = 150L
        const val SPEAK_START_GRACE_MS = 400L
        const val SPEAK_MAX_MS = 30_000L

        fun onMainThread(): (Long, () -> Unit) -> Unit {
            val main = Handler(Looper.getMainLooper())
            return { delayMs, run -> main.postDelayed(run, delayMs) }
        }
    }
}

/** Spoken lines for mid-guide talk. Kannada, Telugu, Malayalam: NEEDS NATIVE REVIEW. */
internal object GuideVoiceLines {
    /** Never let a secret be said into a guide question. */
    val SECRET = Regex("\\b(otp|pin|cvv|password|passcode)\\b|ओटीपी|पिन|பின்|ஓடிபி", RegexOption.IGNORE_CASE)

    private fun t(lang: String, en: String, ta: String, hi: String, kn: String, te: String, ml: String) =
        GuidedStrings.pick(GuidedStrings.normalizeLang(lang), en, ta, hi, kn, te, ml)

    fun notUnderstood(lang: String) = t(
        lang,
        "Sorry, I didn't catch that. You can also use the buttons below.",
        "மன்னிக்கவும், புரியவில்லை. கீழே உள்ள பொத்தான்களையும் பயன்படுத்தலாம்.",
        "माफ़ कीजिए, समझ नहीं आया। आप नीचे के बटन भी दबा सकते हैं।",
        "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ಕೆಳಗಿನ ಬಟನ್‌ಗಳನ್ನೂ ಬಳಸಬಹುದು.",
        "క్షమించండి, అర్థం కాలేదు. కింద ఉన్న బటన్లను కూడా వాడవచ్చు.",
        "ക്ഷമിക്കണം, മനസ്സിലായില്ല. താഴെയുള്ള ബട്ടണുകളും ഉപയോഗിക്കാം.",
    )

    fun askFallback(lang: String) = t(
        lang,
        "Sorry, I can't answer that right now. Let's continue.",
        "மன்னிக்கவும், இப்போது பதில் சொல்ல முடியவில்லை. தொடர்வோம்.",
        "माफ़ कीजिए, अभी जवाब नहीं दे पा रहा। चलिए आगे बढ़ते हैं।",
        "ಕ್ಷಮಿಸಿ, ಈಗ ಉತ್ತರಿಸಲು ಆಗುತ್ತಿಲ್ಲ. ಮುಂದುವರಿಯೋಣ.",
        "క్షమించండి, ఇప్పుడు జవాబు చెప్పలేను. కొనసాగిద్దాం.",
        "ക്ഷമിക്കണം, ഇപ്പോൾ ഉത്തരം പറയാൻ കഴിയുന്നില്ല. നമുക്ക് തുടരാം.",
    )

    fun confirmSwitch(lang: String) = t(
        lang,
        "Shall I stop this guide and start your new request? Say yes or no.",
        "இந்த வழிகாட்டலை நிறுத்தி புதிய வேலையைத் தொடங்கட்டுமா? ஆம் அல்லது இல்லை என்று சொல்லுங்கள்.",
        "क्या यह गाइड रोककर नया काम शुरू करूँ? हाँ या नहीं बोलिए।",
        "ಈ ಮಾರ್ಗದರ್ಶನ ನಿಲ್ಲಿಸಿ ಹೊಸ ಕೆಲಸ ಶುರು ಮಾಡಲೇ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
        "ఈ గైడ్ ఆపి కొత్త పని మొదలుపెట్టనా? అవును లేదా వద్దు అని చెప్పండి.",
        "ഈ ഗൈഡ് നിർത്തി പുതിയ കാര്യം തുടങ്ങട്ടെ? അതെ അല്ലെങ്കിൽ വേണ്ട എന്ന് പറയൂ.",
    )

    fun continuing(lang: String) = t(lang, "Okay, let's continue.", "சரி, தொடர்வோம்.", "ठीक है, आगे बढ़ते हैं।", "ಸರಿ, ಮುಂದುವರಿಯೋಣ.", "సరే, కొనసాగిద్దాం.", "ശരി, നമുക്ക് തുടരാം.")

    /** After a finished guide. */
    fun anythingElse(lang: String) = t(
        lang, "Anything else?", "வேறு ஏதாவது வேண்டுமா?", "और कुछ चाहिए?", "ಇನ್ನೇನಾದರೂ ಬೇಕೇ?", "ఇంకేమైనా కావాలా?", "വേറെ എന്തെങ്കിലും വേണോ?",
    )

    fun whatNext(lang: String) = t(
        lang, "What would you like to do?", "என்ன செய்ய வேண்டும்?", "आप क्या करना चाहते हैं?", "ಏನು ಮಾಡಬೇಕು?", "ఏమి చేయాలి?", "എന്ത് ചെയ്യണം?",
    )

    fun secretWarning(lang: String) = t(
        lang,
        "Never share your OTP or PIN with anyone. Saarthi will never ask for it.",
        "உங்கள் OTP அல்லது PIN-ஐ யாரிடமும் சொல்லாதீர்கள். சாரதி அதைக் கேட்காது.",
        "अपना OTP या PIN किसी को न बताएँ। सारथी कभी नहीं पूछेगा।",
        "ನಿಮ್ಮ OTP ಅಥವಾ PIN ಯಾರಿಗೂ ಹೇಳಬೇಡಿ. ಸಾರಥಿ ಅದನ್ನು ಕೇಳುವುದಿಲ್ಲ.",
        "మీ OTP లేదా PIN ఎవరికీ చెప్పకండి. సారథి దాన్ని ఎప్పుడూ అడగదు.",
        "നിങ്ങളുടെ OTP അല്ലെങ്കിൽ PIN ആരോടും പറയരുത്. സാരഥി അത് ചോദിക്കില്ല.",
    )
}
