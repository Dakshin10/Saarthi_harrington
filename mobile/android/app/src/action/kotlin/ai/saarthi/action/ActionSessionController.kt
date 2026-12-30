package ai.saarthi.action

import ai.saarthi.action.core.ActDone
import ai.saarthi.action.core.ActionExecutor
import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.ActionRunCore
import ai.saarthi.action.core.ConnectionWords
import ai.saarthi.action.core.ActionUi
import ai.saarthi.action.core.Aim
import ai.saarthi.action.core.AppNames
import ai.saarthi.action.core.AppOpening
import ai.saarthi.action.core.AppOpeningText
import ai.saarthi.action.core.ChatPrivacy
import ai.saarthi.action.core.ChosenRows
import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.ConfirmPrompt
import ai.saarthi.action.core.ConfirmPrompter
import ai.saarthi.action.core.GuideExecutor
import ai.saarthi.action.core.GuideLauncher
import ai.saarthi.action.core.GuidePointer
import ai.saarthi.action.core.MessageEdit
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.PrivateText
import ai.saarthi.action.core.OverlayText
import ai.saarthi.action.core.RunEnding
import ai.saarthi.action.core.RunVoice
import ai.saarthi.action.core.Scheduler
import ai.saarthi.action.core.ScreenSource
import ai.saarthi.action.core.StepAction
import ai.saarthi.action.core.SnapshotFreshness
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.StepLog
import ai.saarthi.action.core.TorchControl
import ai.saarthi.action.core.ViewElement
import ai.saarthi.action.core.textOrNull
import ai.saarthi.action.exec.AndroidAppList
import ai.saarthi.action.exec.AndroidIntentLauncher
import ai.saarthi.action.exec.AndroidTorch
import ai.saarthi.action.exec.ChosenRowReader
import ai.saarthi.action.exec.GuideTorchWatch
import ai.saarthi.mode.CapturedScreen
import ai.saarthi.mode.GroundRequest
import ai.saarthi.mode.ModeHost
import ai.saarthi.mode.UserEvent
import ai.saarthi.screen.AddressText
import ai.saarthi.screen.RedactedElement
import ai.saarthi.voice.ControlGrammar
import ai.saarthi.voice.RecorderGuideMic
import android.view.accessibility.AccessibilityWindowInfo
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.Log
import androidx.core.content.edit
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.ZoneId
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/** Consent for "Do it for me" (off until the user agrees; revoking stops any run and clears state). */
object ActionConsent {
    private const val PREFS = "saarthi_action_mode"
    private const val KEY = "consent_v1"

    fun granted(context: Context): Boolean = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY, false)

    fun set(context: Context, granted: Boolean) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit {
            if (granted) putBoolean(KEY, true) else clear()
        }
    }
}

/**
 * Which Guide the app uses: the action loop (default) or the old one. To switch back:
 * `actionSetOldGuide {old: true}` over the bridge, or "old_guide" in this preferences file.
 */
object GuideEngine {
    private const val PREFS = "saarthi_guide_engine"
    private const val KEY = "old_guide"
    private const val USER_OPENS_APPS = "guide_user_opens_apps"
    private const val USER_OPENS_APPS_DEFAULT = true

    /** In Guide the user opens the app; off means Saarthi opens it, as before. */
    fun userOpensApps(context: Context): Boolean =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(USER_OPENS_APPS, USER_OPENS_APPS_DEFAULT)

    fun letUserOpenApps(context: Context, on: Boolean) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit { putBoolean(USER_OPENS_APPS, on) }
    }

    fun usesActionLoop(context: Context): Boolean = !context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY, false)

    fun useOld(context: Context, old: Boolean) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit { putBoolean(KEY, old) }
    }
}

/** Main-thread [Scheduler] for the run core. */
class HandlerScheduler(private val handler: Handler) : Scheduler {
    override fun nowMs(): Long = SystemClock.uptimeMillis()

    override fun post(delayMs: Long, block: () -> Unit): () -> Unit {
        val r = Runnable(block)
        handler.postDelayed(r, delayMs)
        return { handler.removeCallbacks(r) }
    }
}

/** Saarthi's own windows, as far as a tap has to know them. */
interface MovableOverlay {
    /** Under one of Saarthi's windows, or so near the bottom that the bar there would be in the way. */
    fun covers(x: Float, y: Float): Boolean

    fun moveAside()
}

/**
 * Keeps Saarthi's own windows out of the way: before a tap that would land under them they move to
 * the other end of the screen, and the tap waits until they have moved. Stop cancels a waiting tap.
 */
class AvoidOverlayExecutor(
    private val inner: ActionExecutor,
    private val overlay: () -> MovableOverlay?,
    private val clock: Scheduler,
) : ActionExecutor by inner {
    private var turn = 0

    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) =
        clear(covered(x, y), done) { inner.tap(x, y, done) }

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) =
        clear(covered(x, y), done) { inner.longPress(x, y, done) }

    override fun slide(slider: ViewElement, up: Boolean, done: (Outcome) -> Unit) {
        val (left, top, right, bottom) = slider.boundsNorm
        // The handle is pressed wherever it stands, so the whole row has to be free.
        val anywhere = (0..ROW_POINTS).any { i ->
            val x = (left + (right - left) * i / ROW_POINTS) * screenWidth
            (0..2).any { j -> covered(x, (top + (bottom - top) * j / 2) * screenHeight) }
        }
        clear(anywhere, done) { inner.slide(slider, up, done) }
    }

    override fun key(key: ActionKey, done: (Outcome) -> Unit) = inner.key(key, done)

    override fun releaseAll() {
        turn++
        inner.releaseAll()
    }

    private fun covered(x: Float, y: Float): Boolean = overlay()?.covers(x, y) == true

    private fun clear(covered: Boolean, done: (Outcome) -> Unit, then: () -> Unit) {
        if (!covered) {
            then()
            return
        }
        val myTurn = turn
        overlay()?.moveAside()
        clock.post(MOVE_MS) { if (myTurn == turn) then() else done(Outcome.REFUSED) }
    }

    private companion object {
        const val MOVE_MS = 120L
        const val ROW_POINTS = 8
    }
}

/**
 * One "Do it for me" run on the phone: wires [ActionRunCore] to the screen, the overlay, speech,
 * the intent launcher and the backend. Logs reason codes only.
 */
class ActionSessionController(private val host: ModeHost, private val baseExecutor: ActionExecutor) {
    private val service = host.service
    private val main = Handler(Looper.getMainLooper())
    private var overlay: ActionOverlay? = null
    private var link: ActionBackendLink? = null
    private var core: ActionRunCore? = null
    private var language = "en"
    private var lastArgs: Map<String, Any?> = emptyMap()
    private var lastSpeech = ""
    private val chosenRows = ChosenRowReader(service)
    private val executor = AvoidOverlayExecutor(baseExecutor, { overlay }, HandlerScheduler(main))
    private var guided = false
    private var opening: AppOpening? = null
    private var openingTalk: AppOpeningTalk? = null
    private var answerMic: AnswerMic? = null
    private val voice = RunVoice(HandlerScheduler(main), { host.isSpeaking() }) { host.speak(it, language) }

    /** Guide mode: gives up on the step that is being asked. */
    private var anotherWay: () -> Unit = {}
    private var stuckHelp: StuckHelp? = null

    /** Guide mode: the step is being asked again, so its sentence is said again. */
    private var sayAgain = false

    val running: Boolean
        get() = core?.state?.isActive == true

    fun start(args: Map<String, Any?>): Boolean {
        // Consent is for tapping and typing; in guide mode the user does both herself.
        val guide = args["mode"] == "guide"
        if (!guide && !ActionConsent.granted(service)) return false
        val goal = (args["goal"] as? String)?.trim()?.take(400).orEmpty()
        val backendUrl = args["backendUrl"] as? String
        val jwt = args["deviceJwt"] as? String
        val lang = (args["language"] as? String)?.ifBlank { null } ?: host.language
        lateinit var c: ActionRunCore
        val local = ai.saarthi.action.core.LocalDecisionLink.create(goal, lang, guide) { msg ->
            main.post { if (core === c) c.onServerMessage(msg) }
        }
        if (goal.isEmpty() || (local == null &&
                (args["localOnly"] == true || backendUrl.isNullOrBlank() || jwt.isNullOrBlank()))) return false
        language = lang
        val visionConsent = local == null && args["visionConsent"] == true
        lastArgs = args
        lastSpeech = ""
        stop(silent = true)
        guided = guide
        sayAgain = false

        log("run_begin", mapOf("mode" to if (guided) "guide" else "action", "decision" to if (local != null) "device" else "server"))
        val ov = ActionOverlay(service, language, Editing(), guided) {
            log("stop_pressed", emptyMap())
            if (core === c) c.stop()
        }
        overlay = ov
        val seq = AtomicInteger(0)
        val l = if (local != null) null else ActionBackendLink(
            baseUrl = checkNotNull(backendUrl),
            deviceJwt = checkNotNull(jwt),
            onMessage = { msg -> main.post { if (core === c) c.onServerMessage(msg) } },
            onFailure = { code -> main.post { if (core === c) c.onLinkFailure(code) } },
        )
        link = l
        val scheduler = HandlerScheduler(main)
        val screen = ScreenSource {
            host.captureScreen()?.let(::toView)?.also {
                if (it.sensitive) log("action_screen_sensitive", mapOf("reason" to (it.sensitiveReason ?: "otp_or_secret")))
            }
        }
        val launcher = AndroidIntentLauncher(service)
        val apps = AndroidAppList(service, launcher)
        val asksUser = guided && GuideEngine.userOpensApps(service)
        opening = if (asksUser) appOpening(apps, ov, scheduler) else null
        c = ActionRunCore(
            executor = if (guided) guideExecutor(screen, scheduler) else executor,
            screen = screen,
            link = local ?: ai.saarthi.action.core.ActionLink { checkNotNull(l).send(it) },
            prompter = SpokenPrompter(ov),
            ui = Ui(),
            launcher = if (guided) GuideLauncher(launcher) else launcher,
            scheduler = scheduler,
            nextSeq = { seq.incrementAndGet() },
            grounder = { description, _, result ->
                val sid = l?.sessionId
                if (sid == null || backendUrl == null || jwt == null) result(null) else host.groundOnScreen(GroundRequest(description, goal, language, backendUrl, jwt, sid), result)
            },
            teachBack = { steps, lang -> host.startGuidedReplay(guideSteps(steps), lang, goal) },
            torch = if (guided) TorchControl { _, result -> result(false) } else AndroidTorch(service, main),
            log = ::log,
            guided = guided,
            opener = opening,
            keepsPrivate = { asksUser && apps.isHome(it) },
            opensFirst = local?.opensFirst == true,
        )
        core = c
        ov.showRun("")
        // Read on the phone while it leaves Saarthi; only the one app the request names is sent.
        val named = if (local != null) null else CompletableFuture.supplyAsync { AppNames.find(goal, apps.installed()) }
        val namedApp = { runCatching { named?.get(APP_NAMES_MS, TimeUnit.MILLISECONDS) }.getOrNull() }
        val zone = ZoneId.systemDefault()
        val offsetMinutes = zone.rules.getOffset(java.time.Instant.now()).totalSeconds / 60
        // The link sends in order on one thread, so the session opens while the phone leaves Saarthi.
        l?.open(uiLocale = "${if (language == "ta_mixed") "ta" else language}-IN")
        val started = c.start(goal, language, visionConsent, LocalDate.now(zone).toString(), offsetMinutes, namedApp)
        if (guided) stepAsideInSaarthi(c, ov)
        return started
    }

    /** An action run ends when the user opens Saarthi. A guide waits, and must not cover it meanwhile. */
    private fun stepAsideInSaarthi(c: ActionRunCore, ov: ActionOverlay) {
        if (core !== c || overlay !== ov || !c.state.isActive) return
        ov.stepAside(saarthiIsInFront())
        main.postDelayed({ stepAsideInSaarthi(c, ov) }, ASIDE_LOOK_MS)
    }

    /** Its page, not one of the windows it draws over other apps. */
    private fun saarthiIsInFront(): Boolean = runCatching { service.windows }.getOrNull().orEmpty().any {
        it.type == AccessibilityWindowInfo.TYPE_APPLICATION && it.isFocused && it.root?.packageName == service.packageName
    }

    /** Asks the user for every step. It is given no way to send input except going Home at the start. */
    private fun guideExecutor(screen: ScreenSource, scheduler: Scheduler): ActionExecutor {
        val guide = GuideExecutor(baseExecutor, screen, Pointer(), scheduler, GuideTorchWatch(service, main))
        anotherWay = {
            log("guide_another_way_chosen", emptyMap())
            guide.anotherWay()
        }
        host.observeUser { event ->
            main.post {
                logUser(event)
                guide.onUserEvent(event)
                opening?.onUserEvent(event)
            }
        }
        return AvoidOverlayExecutor(guide, { overlay }, HandlerScheduler(main))
    }

    private fun appOpening(apps: AndroidAppList, ov: ActionOverlay, scheduler: Scheduler): AppOpening {
        // Every icon counts, and nothing of this is sent anywhere.
        val whole = ScreenSource { host.captureWholeScreen()?.let(::toView) }
        val talk = AppOpeningTalk(host, ov, language, main, guideMic()) { core?.stop() }
        openingTalk = talk
        return AppOpening(whole, baseExecutor::canControl, apps, talk, scheduler).also { talk.opening = it }
    }

    private inner class Pointer : GuidePointer {
        override fun ring(aim: Aim) {
            // Typing needs the keyboard, which lies outside the ring: the page stays bright then.
            val dim = aim.action != StepAction.TYPE_TEXT
            log("guide_ring", mapOf("does" to aim.action.wire) + StepLog.target(aim.element))
            aim.element?.let { overlay?.showRing(it.boundsNorm, aim.warning, dim) }
        }

        override fun clear() {
            log("guide_ring_removed", emptyMap())
            sayAgain = true
            overlay?.hideRing()
            stuckHelp?.close()
            stuckHelp = null
        }

        override fun hint() {
            log("guide_reminder", emptyMap())
            if (lastSpeech.isNotBlank()) host.speak(lastSpeech, language)
        }

        /** The user may give up on this step, or say what is wrong. The ring stays. */
        override fun stuck() {
            log("guide_other_way_offered", emptyMap())
            val ov = overlay ?: return
            stuckHelp = StuckHelp(HelpOn(ov), language, anotherWay, { core?.steer(it) }, { core?.stop() }) { onHeard, onUnread ->
                val listening = AppOpeningText.get(AppOpeningText.Line.LISTENING, language)
                AnswerMic(
                    host, language, HandlerScheduler(main), guideMic(), { voice.busy },
                    onListening = { on -> ov.showListening(on, listening) }, onHeard, onUnread,
                )
            }.also { it.offer(lastSpeech) }
        }
    }

    private inner class HelpOn(private val ov: ActionOverlay) : StuckHelpView {
        override fun showHelp(label: String, talk: String, onHelp: () -> Unit, onTalk: () -> Unit) = ov.showHelp(label, talk, onHelp, onTalk)

        override fun hideHelp() = ov.hideHelp()

        override fun say(line: String) = host.speak(line, language)
    }

    private fun guideMic() = RecorderGuideMic(PhoneClipReader(service, main))

    /**
     * Stop button, bridge or service teardown. An active run is stopped through the core (which
     * speaks "Stopped" and tells the server); otherwise everything is just cleared quietly.
     */
    fun stop(silent: Boolean = false) {
        val c = core
        if (!silent && c != null && running) {
            c.stop()
            return
        }
        // The old run must not wake up again: its timers and answers belong to nobody now.
        c?.abandon()
        answerMic?.quiet()
        answerMic = null
        stuckHelp?.close()
        stuckHelp = null
        voice.clear()
        openingTalk?.quiet()
        openingTalk = null
        opening = null
        host.observeUser(null)
        overlay?.hideAll()
        overlay = null
        link?.close()
        link = null
        core = null
    }

    private fun closeLinkLater(delayMs: Long) {
        val l = link
        main.postDelayed({ l?.close() }, delayMs)
    }

    private fun canHear(): Boolean =
        service.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    /** The user answered a question: the same request runs again with the answer added. */
    private fun answer(option: String, reasonCode: String?) {
        val goal = lastArgs["goal"] as? String ?: return
        // The server's own date and time questions are worded so that the plain sum parses.
        val full = when (reasonCode) {
            "intent_needs_detail" -> "$goal $option"
            "suggest_settings_page" -> option.takeIf { it in PAGE_CHOICES } ?: return
            else -> "$goal ($option)"
        }
        start(lastArgs + ("goal" to full))
    }

    /** A new request over the connection of the last run; false when there was none. */
    fun startAgain(args: Map<String, Any?>): Boolean = lastArgs.isNotEmpty() && start(lastArgs + args)

    /** The pencil on the confirm card: ends this run and asks again with the new message. */
    private inner class Editing : MessageEditing {
        private fun goal() = lastArgs["goal"] as? String ?: ""

        override fun possible(message: String) = MessageEdit.possible(goal(), message)

        override fun begin() {
            core?.abandon()
        }

        override fun done(message: String, edited: String) {
            val changed = MessageEdit.replace(goal(), message, edited)
            main.post { if (changed == null) cancelled() else start(lastArgs + ("goal" to changed)) }
        }

        override fun cancelled() {
            val line = ActionRunCore.stoppedText(language)
            overlay?.finish(line, success = false)
            host.speak(line, language)
            closeLinkLater(1_000)
        }
    }

    fun steer(text: String) = core?.steer(text)

    fun teachBack() = core?.requestTeachBack()

    /** The confirm card, with its question also read aloud. */
    private inner class SpokenPrompter(private val card: ActionOverlay) : ConfirmPrompter by card {
        override fun ask(prompt: ConfirmPrompt, answer: (ConfirmAnswer) -> Unit) {
            card.ask(prompt, answer)
            val line = prompt.speech.ifBlank { "${OverlayText.get(OverlayText.Key.CONFIRM_TITLE, language)} ${prompt.label}" }
            lastSpeech = line
            voice.say(line)
        }
    }

    private inner class Ui : ActionUi {
        override fun acting(caption: String, speech: String) {
            overlay?.showRun(caption)
            if (speech.isBlank() || (speech == lastSpeech && !sayAgain)) return // the same line twice is noise
            sayAgain = false
            lastSpeech = speech
            voice.say(speech)
        }

        override fun userAnswers() {
            val line = OverlayText.get(OverlayText.Key.PHONE_ASKS, language)
            overlay?.showWaiting(line)
            voice.say(line)
        }

        override fun waiting() {
            val line = OverlayText.get(OverlayText.Key.WAIT, language)
            overlay?.showWaiting(line)
        }

        override fun stillWaiting() {
            voice.moment(OverlayText.get(OverlayText.Key.WAIT, language))
        }

        override fun ripple(x: Float, y: Float) {
            if (!guided) overlay?.ripple(x, y)
        }

        override fun done(done: ActDone) {
            host.observeUser(null)
            val ending = RunEnding.of(done, guided, canHear(), language)
            val said = if (ending is RunEnding.Say && ending.line != done.captionText) ending.line else done.speechText
            voice.say(said)
            when (ending) {
                is RunEnding.Say -> overlay?.finish(ending.line, success = done.outcome == "done")
                is RunEnding.Choose -> offerNext(done)
                is RunEnding.OfferGuide -> offerGuide(ending.line)
                is RunEnding.AskAloud -> askAloud(ending.line, done.reasonCode)
            }
            // Kept open for a while so "Show me how I did that" can still ask for the replay.
            closeLinkLater(TEACH_BACK_WINDOW_MS)
        }

        /** Buttons for a question, or for any other choice the server sends. */
        private fun offerNext(done: ActDone) {
            val ov = overlay ?: return
            val asks = done.outcome == "ask_user"
            val options = if (asks) done.chips + OverlayText.get(OverlayText.Key.NO, language) else done.chips
            ov.offer(done.captionText.ifBlank { done.speechText }, options, celebrate = done.outcome == "done") { i ->
                when {
                    asks && i in done.chips.indices -> main.post {
                        if (overlay === ov && !running) answer(done.chips[i], done.reasonCode)
                    }
                    !asks && i == 0 && done.teachBackAvailable -> teachBack()
                }
            }
            main.postDelayed({ if (overlay === ov && !running) ov.dismiss() }, OFFER_MS)
        }

        /** The same request again, with the user doing the steps. */
        private fun offerGuide(line: String) {
            val ov = overlay ?: return
            val options = listOf(OverlayText.get(OverlayText.Key.YES_GUIDE, language), OverlayText.get(OverlayText.Key.NO, language))
            ov.offer(line, options, celebrate = false) { i ->
                if (i == 0) main.post { start(lastArgs + ("mode" to "guide")) }
            }
            main.postDelayed({ if (overlay === ov && !running) ov.dismiss() }, OFFER_MS)
        }

        /** An open question: the microphone opens after it, and "Talk" opens it again. */
        private fun askAloud(question: String, reasonCode: String?) {
            val ov = overlay ?: return
            val close = {
                answerMic?.quiet()
                ov.hideAll()
            }
            val talk = AppOpeningText.get(AppOpeningText.Line.TALK, language)
            val mic = AnswerMic(
                host, language, HandlerScheduler(main), guideMic(), { voice.busy },
                onListening = { on -> ov.showListening(on, AppOpeningText.get(AppOpeningText.Line.LISTENING, language)) },
                onHeard = { heard ->
                    close()
                    if (ControlGrammar.match(heard) !in ENDS) answer(heard, reasonCode)
                },
                onUnread = { voice.say(OverlayText.get(OverlayText.Key.NOT_HEARD, language).replace("{x}", talk)) },
            )
            answerMic = mic
            val options = listOf(talk, OverlayText.get(OverlayText.Key.NO, language))
            ov.hideAll() // the run is over: no Stop button that would do nothing
            ov.askDuringRun(question, options) { i -> if (i == 0) mic.toggle() else close() }
            mic.openAfterQuestion()
            main.postDelayed({ if (answerMic === mic && overlay === ov && !running) close() }, QUESTION_MS)
        }

        override fun stopped(speech: String) {
            answerMic?.quiet()
            host.observeUser(null)
            overlay?.finish(speech, success = false)
            voice.clear()
            host.speak(speech, language) // the user pressed Stop: this line does not wait
            // Give the STOP message a moment to leave before the link closes.
            closeLinkLater(3_000)
        }

        override fun failed(reasonCode: String) {
            host.observeUser(null)
            val offline = ConnectionWords.isConnection(reasonCode)
            val lines = if (offline) ConnectionWords.LOST else if (guided) GUIDE_FAILED else FAILED
            val line = lines[language] ?: lines.getValue("en")
            voice.say(line)
            // Guiding needs the same connection, so it is not offered then.
            if (guided || offline) overlay?.finish(line, success = false) else offerGuide(line)
            closeLinkLater(1_000)
            log("action_failed", mapOf("reason" to reasonCode))
        }
    }

    /** What of [label] may leave the phone for this request. */
    private fun sendable(label: String?, e: RedactedElement, pkg: String, places: Set<String>): String? {
        if (label != null && AddressText.isOneOf(label, places)) return AddressText.HIDDEN
        val goal = lastArgs["goal"] as? String ?: ""
        val withoutOthers = ChatPrivacy.mask(label, e.viewId, pkg, goal)
        return PrivateText.mask(withoutOthers, pkg, e.inList, isField = e.role == "edit_text", goal)
    }

    /**
     * The tappable parent, found by place: a label inside a button carries that button's bounds. The
     * captured id is a position in a list that is filtered later, so it can point at a neighbour.
     */
    private fun parentOf(e: RedactedElement, all: List<RedactedElement>): String? {
        if (e.clickable || e.clickableAncestorId == null) return null
        return all.firstOrNull { it.clickable && SnapshotFreshness.samePlace(it.boundsNorm, e.boundsNorm) }?.id
    }

    private fun toView(c: CapturedScreen): SnapshotView =
        toView(c, AddressText.placesNamed(c.snapshot.elements.flatMap { listOfNotNull(it.text, it.contentDesc) }))

    private fun toView(c: CapturedScreen, places: Set<String>): SnapshotView = SnapshotView(
        snapshotId = c.snapshot.snapshotId,
        packageName = c.snapshot.packageName,
        elements = ChosenRows.mark(c.snapshot.elements.map { e ->
            ViewElement(
                id = e.id,
                role = e.role,
                text = sendable(e.text, e, c.snapshot.packageName, places),
                desc = sendable(e.contentDesc, e, c.snapshot.packageName, places),
                clickable = e.clickable,
                visible = e.visible,
                boundsNorm = e.boundsNorm,
                clickableAncestorId = parentOf(e, c.snapshot.elements),
                scrollable = e.scrollable,
                checked = e.checked,
                inList = e.inList,
                leftOut = e.leftOut,
                enabled = e.enabled,
            )
        }, chosenRows.read(c.snapshot.packageName, c.screenWidth, c.screenHeight)),
        screenWidth = c.screenWidth,
        screenHeight = c.screenHeight,
        capturedAtMs = SystemClock.uptimeMillis(),
        sensitive = c.sensitive || c.snapshot.isSensitive,
        sensitiveReason = c.sensitiveReason,
        signature = c.snapshot.signature,
        imeVisible = c.snapshot.imeVisible,
        truncated = c.snapshot.truncated,
    ).let { view ->
        if (view.sensitive || view.packageName != "com.android.settings") return@let view
        // Only add evidence for the visible, public settings page.
        val names = view.elements.filter { it.visible }.map { it.label.lowercase() }.toSet()
        view.copy(
            fontScale = if (names.any { it in setOf("text size", "font size", "display", "display size and text") })
                runCatching { android.provider.Settings.System.getFloat(service.contentResolver,
                    android.provider.Settings.System.FONT_SCALE) }.getOrNull() else null,
            bluetoothOn = if ("bluetooth" in names) ai.saarthi.device.PhoneState.read(
                service, ai.saarthi.resolve.PostSpec.Device.BLUETOOTH
            )?.takeIf { it == 0 || it == 1 }?.let { it == 1 } else null,
            dndOn = if ("do not disturb" in names) interruptionState() else null,
        )
    }

    private fun interruptionState(): Boolean? = runCatching {
        val manager = service.getSystemService(android.app.NotificationManager::class.java)
        when (manager.currentInterruptionFilter) {
            android.app.NotificationManager.INTERRUPTION_FILTER_ALL -> false
            android.app.NotificationManager.INTERRUPTION_FILTER_NONE,
            android.app.NotificationManager.INTERRUPTION_FILTER_ALARMS,
            android.app.NotificationManager.INTERRUPTION_FILTER_PRIORITY -> true
            else -> null
        }
    }.getOrNull()

    /** Teach-back steps in the guide's step format: the user taps each one; nothing is automated. */
    private fun guideSteps(steps: JSONArray): String {
        val out = JSONArray()
        for (i in 0 until steps.length()) {
            val s = steps.optJSONObject(i) ?: continue
            val label = s.textOrNull("label") ?: continue
            out.put(
                JSONObject()
                    .put("step_id", "tb${i + 1}")
                    .put("caption_text", s.textOrNull("caption_text") ?: label)
                    .put("speech_text", s.textOrNull("speech_text") ?: label)
                    .put("labels", JSONArray().put(label)),
            )
        }
        return out.toString()
    }

    /** What the user did, without its words. Whether it was the asked control says action_result_sent. */
    private fun logUser(event: UserEvent) {
        when (event) {
            is UserEvent.Clicked -> log("guide_user_tapped", mapOf("place" to StepLog.place(event.source.boundsNorm)))
            is UserEvent.Typed -> log("guide_user_typed", mapOf("letters" to event.text.length))
            UserEvent.Scrolled -> Unit
        }
    }

    private fun log(event: String, fields: Map<String, Any?>) {
        Log.i(TAG, "$event ${fields.entries.joinToString(" ") { "${it.key}=${it.value}" }}")
    }

    private companion object {
        const val ASIDE_LOOK_MS = 300L
        private val PAGE_CHOICES = setOf("Battery", "Storage", "Bluetooth", "Wi-Fi", "Location", "Do not disturb")
            .map { "Open $it settings" }.toSet()
        const val TAG = "SaarthiAction"
        const val TEACH_BACK_WINDOW_MS = 120_000L
        const val OFFER_MS = 25_000L

        /** Without the names the server works the request out as before. */
        const val APP_NAMES_MS = 400L

        /** Spoken instead of an answer: the user does not want to go on. */
        val ENDS = setOf(ControlGrammar.Command.STOP, ControlGrammar.Command.NO)

        /** Long enough to hear the question, answer, and try once more. */
        const val QUESTION_MS = 40_000L
        // NEEDS NATIVE REVIEW: every line except English.
        val GUIDE_FAILED = mapOf(
            "en" to "I could not find the next step. Please ask me again.",
            "ta" to "அடுத்த படி கிடைக்கவில்லை. மீண்டும் கேளுங்கள்.",
            "ta_mixed" to "Adutha step kidaikkala. Thirumba kelunga.",
            "hi" to "मुझे अगला कदम नहीं मिला। कृपया फिर से पूछें।",
            "kn" to "ಮುಂದಿನ ಹಂತ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಕೇಳಿ.",
            "te" to "తర్వాతి అడుగు దొరకలేదు. దయచేసి మళ్ళీ అడగండి.",
            "ml" to "അടുത്ത ഘട്ടം കണ്ടെത്താനായില്ല. ദയവായി വീണ്ടും ചോദിക്കൂ.",
        )
        val FAILED = mapOf(
            "en" to "I could not finish this. Shall I guide you instead?",
            "ta" to "இதை என்னால் முடிக்க முடியவில்லை. உங்களுக்கு வழிகாட்டட்டுமா?",
            "ta_mixed" to "Idha mudikka mudiyala. Ungalukku vazhi kaattattuma?",
            "hi" to "मैं इसे पूरा नहीं कर पाया। क्या मैं आपको रास्ता दिखाऊँ?",
            "kn" to "ಇದನ್ನು ಮುಗಿಸಲು ಆಗಲಿಲ್ಲ. ನಿಮಗೆ ದಾರಿ ತೋರಿಸಲೇ?",
            "te" to "ఇది పూర్తి చేయలేకపోయాను. మీకు దారి చూపించనా?",
            "ml" to "ഇത് പൂർത്തിയാക്കാൻ കഴിഞ്ഞില്ല. പകരം വഴി കാണിക്കട്ടെ?",
        )
    }
}
