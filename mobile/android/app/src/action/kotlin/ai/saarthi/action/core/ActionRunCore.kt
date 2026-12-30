package ai.saarthi.action.core

import org.json.JSONArray
import org.json.JSONObject

/** Sends action_* messages to the backend. */
fun interface ActionLink {
    fun send(message: JSONObject)
}

/** Captures the current screen as a redacted snapshot (null when it cannot be read). */
fun interface ScreenSource {
    fun capture(): SnapshotView?
}

enum class ConfirmAnswer(val wire: String) { APPROVED("approved"), DENIED("denied"), TIMEOUT("timeout") }

data class ConfirmPrompt(
    val commandId: String,
    val label: String,
    val speech: String,
    val reason: String?,
    val details: ConfirmDetails? = null,
)

/** The confirm card. [answer] may be called at most once; anything else counts as a denial. */
interface ConfirmPrompter {
    fun ask(prompt: ConfirmPrompt, answer: (ConfirmAnswer) -> Unit)

    fun dismiss()
}

/** What the user sees and hears. Speech and captions come from the server, except "Stopped". */
interface ActionUi {
    fun acting(caption: String, speech: String)

    fun ripple(x: Float, y: Float)

    /** Android asks the user something; the run goes on once it is answered. */
    fun userAnswers() = Unit

    /** This run will stop and ask before it sends or saves. */
    fun willAsk() = Unit

    /** The user said yes on the confirm card. */
    fun confirmed() = Unit

    fun done(done: ActDone)

    /** The server is taking a while: the user must not be left in silence. */
    fun waiting()

    /** The same wait goes on: the line may be spoken now. Once per wait. */
    fun stillWaiting() = Unit

    fun stopped(speech: String)

    fun failed(reasonCode: String)
}

/** Launches apps and the allow-listed intents (calendar entry, timer, a settings page). */
interface IntentLauncher {
    fun openApp(packageName: String): Boolean

    fun openIntent(spec: Map<String, Any?>): Boolean
}

/** Switches the torch. Answers true only when the phone reported the asked state. */
fun interface TorchControl {
    fun set(on: Boolean, result: (Boolean) -> Unit)
}

/** Vision rung: grounds a described target to a normalized point (null when it cannot). */
fun interface VisionGrounder {
    fun ground(description: String, view: SnapshotView, result: (Pair<Float, Float>?) -> Unit)
}

/** Plays a finished run back through guide mode ("Show me how I did that"). Never taps. */
fun interface TeachBackPlayer {
    fun play(steps: JSONArray, language: String)
}

/** Time and delayed work, on the thread that owns the core. */
interface Scheduler {
    fun nowMs(): Long

    /** Runs [block] after [delayMs]; the returned function cancels it. */
    fun post(delayMs: Long, block: () -> Unit): () -> Unit
}

/**
 * The phone side of one action run, with no Android types.
 *
 * Loop discipline:
 * - One command at a time. A command id runs at most once; a repeat gets the same result again.
 * - A command planned on another snapshot is answered INVALID (stale_snapshot) and not run.
 * - Every step is re-checked on a fresh capture: the planned element must still be there (same
 *   label and role) and the local veto must still allow it. Otherwise the chunk stops and the
 *   server re-plans from the new screen.
 * - A confirm card that is dismissed, times out or fails counts as "no" (fails closed).
 * - A step with no answer from the executor in time is UNKNOWN: the run stops.
 * - Stop works from every state: inputs are released, late callbacks are ignored, and "Stopped"
 *   is spoken at once in the user's language.
 *
 * All methods must be called on one thread (the main thread in the app).
 */
class ActionRunCore(
    private val executor: ActionExecutor,
    private val screen: ScreenSource,
    private val link: ActionLink,
    private val prompter: ConfirmPrompter,
    private val ui: ActionUi,
    private val launcher: IntentLauncher,
    private val scheduler: Scheduler,
    private val nextSeq: () -> Int,
    private val grounder: VisionGrounder = VisionGrounder { _, _, result -> result(null) },
    private val teachBack: TeachBackPlayer = TeachBackPlayer { _, _ -> },
    /** Guide mode is given none: there the user switches the torch. */
    private val torch: TorchControl = TorchControl { _, result -> result(false) },
    private val log: (event: String, fields: Map<String, Any?>) -> Unit = { _, _ -> },
    /** Guide mode: the user does every step, so steps have no time limit and no confirm card. */
    private val guided: Boolean = false,
    /** Guide mode: the user opens the app; null opens it for them. Settings are always opened. */
    private val opener: AppOpener? = null,
    /** Screens whose content stays on the phone (the home screen): only the package is sent. */
    private val keepsPrivate: (String) -> Boolean = { false },
    /**
     * The first step only opens a page and is decided on the phone: then a run that starts in Saarthi
     * goes straight to that page. Leaving for the home screen and reading it took over four seconds.
     */
    private val opensFirst: Boolean = false,
) {
    enum class State {
        IDLE,

        /** Leaving Saarthi's own screen (it is never read or tapped) before the first capture. */
        PREPARING,
        AWAITING_SERVER,
        CONFIRMING,
        EXECUTING,
        DONE,
        STOPPED,
        ;

        val isActive: Boolean
            get() = this == PREPARING || this == AWAITING_SERVER || this == CONFIRMING || this == EXECUTING
    }

    var state: State = State.IDLE
        private set
    var runId: String? = null
        private set
    var language: String = "en"
        private set
    private var visionConsent = false

    /** The snapshot the server is planning on (the last one sent). */
    private var sentView: SnapshotView? = null
    private val results = LinkedHashMap<String, JSONObject>()
    private var currentCommandId: String? = null
    private var lookAgain = false
    private var epoch = 0

    /** Since when the user is answering a question of Android, and how long the user was waited for. */
    private var answeringSinceMs: Long? = null
    private var pausedMs = 0L
    private var coveredSinceMs: Long? = null

    /** When the last message left for the server, to log how long it took to answer. */
    private var sentAtMs = 0L
    private var waits = 0

    /** Only for the log. */
    private var stepsLogged = 0
    /** Command ids the user said yes to (a confirmed step runs alone, once). */
    private val confirmed = mutableSetOf<String>()
    private val timers = mutableListOf<() -> Unit>()

    // --- entry points ---------------------------------------------------------------------

    /** Returns false only when a run is already active. Later failures are told through [ActionUi.failed]. */
    fun start(goal: String, language: String, visionConsent: Boolean, localDate: String?, utcOffsetMinutes: Int?, namedApp: () -> FoundApp? = { null }): Boolean {
        if (state.isActive) return false
        reset()
        this.language = language
        this.visionConsent = visionConsent
        state = State.PREPARING
        val begin = { view: SnapshotView -> sendStart(view, goal, localDate, utcOffsetMinutes, namedApp()) }
        val view = usableScreen()
        if (view != null) {
            begin(view)
        } else if (opensFirst && executor.userIsInSaarthi()) {
            begin(SnapshotView(UNREAD, UNREAD, emptyList(), executor.screenWidth, executor.screenHeight, scheduler.nowMs()))
        } else {
            // Started from Saarthi itself: go Home, then wait until another app's screen can be read.
            executor.leaveSaarthi { }
            awaitScreen(scheduler.nowMs() + PREPARE_TIMEOUT_MS, epoch, begin)
        }
        return true
    }

    private fun usableScreen(): SnapshotView? = if (executor.canControl()) screen.capture() else null

    private fun awaitScreen(deadlineMs: Long, myEpoch: Int, ready: (SnapshotView) -> Unit) {
        timers += scheduler.post(PREPARE_POLL_MS) {
            if (myEpoch != epoch || state != State.PREPARING) return@post
            val view = usableScreen()
            when {
                view != null -> ready(view)
                scheduler.nowMs() >= deadlineMs -> fail("no_screen")
                else -> awaitScreen(deadlineMs, myEpoch, ready)
            }
        }
    }

    private fun sendStart(view: SnapshotView, goal: String, localDate: String?, utcOffsetMinutes: Int?, app: FoundApp?) {
        if (view.sensitive) return fail("sensitive_screen")
        state = State.AWAITING_SERVER
        sentView = view
        link.send(
            JSONObject()
                .put("type", "action_start")
                .put("seq", nextSeq())
                .put("goal", goal)
                .put("mode", if (guided) "guide" else "action")
                .put("language", language)
                .put("vision_consent", visionConsent)
                .put("local_date", localDate ?: JSONObject.NULL)
                .put("app", app?.let { JSONObject().put("package", it.packageName).put("name", it.name.take(MAX_APP_NAME)) } ?: JSONObject.NULL)
                .put("utc_offset_minutes", utcOffsetMinutes ?: JSONObject.NULL)
                .put("screen", wireScreen(view)),
        )
        armServerTimeout()
        log("action_start_sent", mapOf("elements" to view.elements.size))
    }

    private fun wireScreen(view: SnapshotView): JSONObject =
        if (keepsPrivate(view.packageName)) {
            ActionWire.snapshotJson(view.copy(elements = emptyList(), truncated = false))
        } else {
            ActionWire.snapshotJson(view, executor.hasMoreBelow())
        }

    /** Ends whatever the phone or the user is in the middle of. */
    private fun releaseInputs() {
        executor.releaseAll()
        opener?.cancel()
    }

    /** The backend could not be reached. The run ends now; nothing more is tapped. */
    fun onLinkFailure(code: String) {
        if (state == State.PREPARING || state == State.AWAITING_SERVER) fail("link_$code")
    }

    /** An answer came only after the connection was broken for a while: the screen is read again first. */
    fun onLinkRestored() {
        lookAgain = true
        log("action_link_restored", emptyMap())
    }

    private fun fail(reasonCode: String) {
        epoch++
        state = State.DONE
        currentCommandId = null
        cancelTimers()
        prompter.dismiss()
        releaseInputs()
        ui.failed(reasonCode)
    }

    fun onServerMessage(msg: JSONObject) {
        when (msg.optString("type")) {
            "action_step", "confirm_action" -> {
                val cmd = ActionWire.parseCommand(msg)
                if (cmd == null) {
                    log("action_command_malformed", emptyMap())
                    return
                }
                onCommand(cmd)
            }
            "action_done" -> ActionWire.parseDone(msg)?.let(::onDone)
            "action_teach_back" -> {
                if (msg.optString("run_id") == runId) teachBack.play(msg.optJSONArray("steps") ?: JSONArray(), language)
            }
        }
    }

    fun stop() {
        val wasActive = state.isActive
        epoch++
        state = State.STOPPED
        releaseInputs()
        prompter.dismiss()
        cancelTimers()
        currentCommandId = null
        ui.stopped(stoppedText(language))
        val id = runId
        if (wasActive && id != null) {
            link.send(JSONObject().put("type", "action_control").put("seq", nextSeq()).put("run_id", id).put("command", "STOP"))
        }
        log("action_stop", mapOf("was_active" to wasActive))
    }

    /** Ends the run without a word (the user is changing the message). Nothing more is tapped. */
    fun abandon() {
        val id = runId
        val wasActive = state.isActive
        epoch++
        state = State.STOPPED
        cancelTimers()
        prompter.dismiss()
        releaseInputs()
        currentCommandId = null
        if (wasActive && id != null) {
            link.send(JSONObject().put("type", "action_control").put("seq", nextSeq()).put("run_id", id).put("command", "STOP"))
        }
        log("action_abandon", mapOf("was_active" to wasActive))
    }

    fun steer(text: String) {
        val id = runId ?: return
        if (state == State.DONE || state == State.STOPPED || state == State.IDLE || text.isBlank()) return
        link.send(
            JSONObject().put("type", "action_control").put("seq", nextSeq()).put("run_id", id)
                .put("command", "STEER").put("text", text.take(200)),
        )
    }

    /** "Show me how I did that": asks the server for the guide replay of the finished run. */
    fun requestTeachBack() {
        val id = runId ?: return
        if (state != State.DONE) return
        link.send(JSONObject().put("type", "action_control").put("seq", nextSeq()).put("run_id", id).put("command", "TEACH_BACK"))
    }

    // --- commands -------------------------------------------------------------------------

    private fun onCommand(cmd: ActCommand) {
        if (state == State.IDLE || state == State.DONE || state == State.STOPPED) return
        if (runId == null && state == State.AWAITING_SERVER) runId = cmd.runId
        if (cmd.runId != runId) return
        results[cmd.commandId]?.let {
            // Run-once: a repeated command id gets the same answer and is never executed again.
            link.send(it)
            return
        }
        if (state != State.AWAITING_SERVER) return
        cancelTimers()
        currentCommandId = cmd.commandId
        log(
            "action_command",
            mapOf("rung" to cmd.rung, "steps" to cmd.steps.size, "server_ms" to scheduler.nowMs() - sentAtMs),
        )
        val planned = sentView
        cmd.steps.firstOrNull()?.let { first ->
            log(
                "action_target",
                mapOf("mode" to if (guided) "guide" else "action", "step" to ++stepsLogged, "does" to first.action.wire) +
                    StepLog.target(planned?.element(first.elementId)),
            )
        }
        if (planned == null || cmd.snapshotId != planned.snapshotId) {
            finish(cmd, Outcome.INVALID, 0, "stale_snapshot")
            return
        }
        // A guided step touches nothing, and its control is looked up again before it is shown.
        val old = lookAgain || SnapshotFreshness.isStale(planned, scheduler.nowMs())
        lookAgain = false
        if (!guided && old && !stillShowing(cmd, planned)) {
            finish(cmd, Outcome.INVALID, 0, "stale_snapshot")
            return
        }
        var needsConfirm = cmd.requiresConfirm && !guided
        var confirmReason = cmd.confirmReason
        val kept = mutableListOf<ActStep>()
        for ((i, step) in (if (guided) cmd.steps.take(1) else cmd.steps).withIndex()) {
            when (val v = LocalActionSafety.check(step, planned, guided)) {
                is LocalActionSafety.Verdict.Refuse -> {
                    if (i == 0) {
                        finish(cmd, Outcome.REFUSED, 0, "local_veto:${v.reason}")
                        return
                    }
                    break
                }
                is LocalActionSafety.Verdict.Confirm -> {
                    if (i == 0) {
                        needsConfirm = !guided
                        confirmReason = confirmReason ?: v.reason
                        kept += step
                    }
                    break
                }
                LocalActionSafety.Verdict.Allow -> kept += step
            }
            if (needsConfirm) break // a confirmed step always runs alone
        }
        if (needsConfirm) {
            askConfirm(cmd, kept.take(1), planned, confirmReason)
        } else {
            execute(cmd, kept, planned)
        }
    }

    /**
     * After a slow answer: does the step still fit the screen? One that needs a "yes" must find the
     * whole page as it was; any other one only its own control. Each later step is looked up again.
     */
    private fun stillShowing(cmd: ActCommand, planned: SnapshotView): Boolean {
        val fresh = screen.capture() ?: return false
        val needsYes = cmd.requiresConfirm ||
            cmd.steps.any { LocalActionSafety.check(it, planned) is LocalActionSafety.Verdict.Confirm }
        return if (needsYes) {
            SnapshotFreshness.sameScreen(planned, fresh, scheduler.nowMs())
        } else {
            SnapshotFreshness.sameTarget(planned, fresh, cmd.steps.first().elementId, scheduler.nowMs())
        }
    }

    private fun askConfirm(cmd: ActCommand, steps: List<ActStep>, planned: SnapshotView, reason: String?) {
        state = State.CONFIRMING
        val myEpoch = epoch
        val askedAtMs = scheduler.nowMs()
        var answered = false
        val step = steps.first()
        val label = planned.element(step.elementId)?.label?.ifBlank { null } ?: step.label.orEmpty()
        val onAnswer: (ConfirmAnswer) -> Unit = answer@{ answer ->
            if (answered || myEpoch != epoch || state != State.CONFIRMING || currentCommandId != cmd.commandId) return@answer
            answered = true
            cancelTimers()
            prompter.dismiss()
            pausedMs += scheduler.nowMs() - askedAtMs
            log("action_confirm", mapOf("answer" to answer.wire))
            if (answer == ConfirmAnswer.APPROVED) {
                confirmed += cmd.commandId
                ui.confirmed()
                execute(cmd, steps, planned)
            } else {
                // A negative answer is terminal even if the link never responds.
                val refusal = JSONObject().put("type", "action_result").put("seq", nextSeq())
                    .put("run_id", cmd.runId).put("command_id", cmd.commandId)
                    .put("outcome", "REFUSED").put("executed", 0)
                    .put("reason_code", "user_${answer.wire}").put("confirm", answer.wire)
                    .put("screen", JSONObject.NULL)
                epoch++
                state = State.STOPPED
                currentCommandId = null
                releaseInputs()
                link.send(refusal)
                ui.stopped(stoppedText(language))
            }
        }
        log("action_confirm_shown", mapOf("reason" to reason))
        timers += scheduler.post(CONFIRM_TIMEOUT_MS) { onAnswer(ConfirmAnswer.TIMEOUT) }
        try {
            // Only the server's confirm message carries a question; a step the phone itself stopped
            // carries a progress sentence, which must not be shown as one.
            val question = if (cmd.requiresConfirm) cmd.speechText else ""
            val details = if (cmd.requiresConfirm) cmd.details else null
            prompter.ask(ConfirmPrompt(cmd.commandId, label, question, reason, details), onAnswer)
        } catch (_: RuntimeException) {
            onAnswer(ConfirmAnswer.DENIED) // a card that cannot be shown is a "no"
        }
    }

    private fun execute(cmd: ActCommand, steps: List<ActStep>, planned: SnapshotView) {
        state = State.EXECUTING
        if (steps.any { it.intent?.optString("kind") in ASKS_LATER }) ui.willAsk()
        // After a "yes" the caption is the question that was just answered: not shown again.
        // The user opens the app: the opener has its own words, and nothing says "Opening" yet.
        when {
            openedByUser(steps.firstOrNull()) -> Unit
            cmd.commandId in confirmed -> ui.acting("", "")
            else -> ui.acting(cmd.captionText, cmd.speechText)
        }
        runStep(cmd, steps, planned, 0, epoch)
    }

    private fun openedByUser(step: ActStep?): Boolean =
        opener != null && step?.action == StepAction.OPEN_APP && step.packageName != SETTINGS_PACKAGE

    private fun runStep(cmd: ActCommand, steps: List<ActStep>, planned: SnapshotView, i: Int, myEpoch: Int) {
        if (myEpoch != epoch || state != State.EXECUTING) return
        if (planned.snapshotId == UNREAD) {
            openFromSaarthi(cmd, steps)
            return
        }
        if (i == steps.size) {
            finish(cmd, Outcome.DONE, i, null)
            return
        }
        if (guided && usableScreen() == null) {
            // Locked, or back in Saarthi: the user is waited for.
            timers += scheduler.post(GUIDE_POLL_MS) { runStep(cmd, steps, planned, i, myEpoch) }
            return
        }
        if (userIsAnswering { runStep(cmd, steps, planned, i, myEpoch) }) return
        if (executor.userIsInSaarthi()) {
            stop()
            return
        }
        if (!executor.canControl()) {
            if (guided) {
                // The notifications were pulled down just now, or the phone was locked: waited for, as above.
                timers += scheduler.post(GUIDE_POLL_MS) { runStep(cmd, steps, planned, i, myEpoch) }
            } else {
                finish(cmd, Outcome.REFUSED, i, "cannot_control")
            }
            return
        }
        val fresh = screen.capture()
        if (fresh == null) {
            finish(cmd, Outcome.REFUSED, i, "no_screen")
            return
        }
        val step = steps[i]
        // Re-identify the planned element on the screen as it is now.
        val freshStep = if (step.elementId != null) {
            val plannedEl = planned.element(step.elementId)
            val found = plannedEl?.let { SnapshotFreshness.reidentify(it, fresh, planned.takeIf { cmd.commandId !in confirmed }) }
            if (found == null || !found.enabled) {
                val reason = if (i == 0) "target_not_found" else "chunk_revalidation_failed"
                finish(cmd, if (i == 0) Outcome.INVALID else Outcome.DONE, i, reason)
                return
            }
            step.copy(elementId = found.id)
        } else {
            step
        }
        when (val v = LocalActionSafety.check(freshStep, fresh, guided)) {
            is LocalActionSafety.Verdict.Refuse -> {
                finish(cmd, Outcome.REFUSED, i, "local_veto:${v.reason}")
                return
            }
            is LocalActionSafety.Verdict.Confirm -> if (!guided && !(i == 0 && cmd.commandId in confirmed)) {
                // The fresh screen needs a "yes" this chunk did not get: stop and let the server ask.
                finish(cmd, if (i == 0) Outcome.INVALID else Outcome.DONE, i, "confirm_needed")
                return
            }
            LocalActionSafety.Verdict.Allow -> Unit
        }
        val place = freshStep.pointNorm
        if (place != null) {
            // Nobody can check the name of a bare place: it is only ever shown, never pressed.
            if (!guided) {
                finish(cmd, Outcome.REFUSED, i, "point_only_in_guide")
                return
            }
            if (fresh.packageName != planned.packageName || fresh.signature != planned.signature) {
                finish(cmd, Outcome.INVALID, i, "vision_screen_changed")
                return
            }
        }
        val target = if (place == null) {
            ActionCommandMapper.resolve(freshStep, fresh)
        } else {
            ActionCommandMapper.resolveVisionPoint(place.first, place.second, fresh)
        }
        if (!guided && covered(target)) {
            val now = scheduler.nowMs()
            val since = coveredSinceMs ?: now.also { coveredSinceMs = it }
            if (now - since >= COVER_LIMIT_MS) {
                finish(cmd, if (i == 0) Outcome.INVALID else Outcome.DONE, i, "target_covered")
            } else {
                timers += scheduler.post(LOOK_AGAIN_MS) { runStep(cmd, steps, planned, i, myEpoch) }
            }
            return
        }
        coveredSinceMs = null
        var answered = false
        val limit = if (target is ActionCommandMapper.Target.NeedsGrounding) VISION_STEP_TIMEOUT_MS else STEP_TIMEOUT_MS
        val cancelTimeout = if (guided) ({}) else scheduler.post(limit) {
            if (!answered && myEpoch == epoch) {
                answered = true
                executor.releaseAll()
                finish(cmd, Outcome.UNKNOWN, i, "step_timeout")
            }
        }
        timers += cancelTimeout
        val warning = cmd.warning || cmd.requiresConfirm || LocalActionSafety.check(freshStep, fresh) is LocalActionSafety.Verdict.Confirm
        val aimed = if (place == null) aimedAt(target, freshStep, fresh) else ActionCommandMapper.spotAt(place.first, place.second, fresh)
        executor.aim(Aim(freshStep.action, aimed, fresh, warning))
        val pending = {
            !answered && myEpoch == epoch && state == State.EXECUTING && currentCommandId == cmd.commandId
        }
        if (!pending()) return
        perform(target, freshStep, fresh, pending) { outcome, reason ->
            if (answered || myEpoch != epoch) return@perform
            answered = true
            cancelTimeout()
            when (outcome) {
                Outcome.DONE -> {
                    timers += scheduler.post(STEP_GAP_MS) { runStep(cmd, steps, planned, i + 1, myEpoch) }
                }
                else -> finish(cmd, outcome, i, reason ?: executor.reason ?: "executor_${outcome.name.lowercase()}")
            }
        }
    }

    /** Nothing was read yet, so nothing but the allowed intent may happen. */
    private fun openFromSaarthi(cmd: ActCommand, steps: List<ActStep>) {
        val target = steps.singleOrNull()?.takeIf { it.action == StepAction.OPEN_INTENT }?.let { ActionCommandMapper.resolve(it, checkNotNull(sentView)) }
        val may = executor.userIsInSaarthi() || executor.canControl()
        if (target is ActionCommandMapper.Target.OpenIntent && may && launcher.openIntent(target.spec)) {
            finish(cmd, Outcome.DONE, 1, null)
            return
        }
        // Saarthi may still be in front: the next step needs a screen that can be read.
        val reason = if (may) "open_intent_failed" else "cannot_control"
        if (executor.userIsInSaarthi()) executor.leaveSaarthi { }
        val deadlineMs = scheduler.nowMs() + PREPARE_TIMEOUT_MS
        val myEpoch = epoch
        fun look() {
            if (myEpoch != epoch || state != State.EXECUTING) return
            when {
                usableScreen() != null -> finish(cmd, Outcome.REFUSED, 0, reason)
                scheduler.nowMs() >= deadlineMs -> fail("no_screen")
                else -> timers += scheduler.post(PREPARE_POLL_MS, ::look)
            }
        }
        look()
    }

    /** A notification has come down over the target: it goes away by itself after a few seconds. */
    private fun covered(target: ActionCommandMapper.Target): Boolean = when (target) {
        is ActionCommandMapper.Target.Tap -> executor.coveredAt(target.x, target.y)
        is ActionCommandMapper.Target.LongPress -> executor.coveredAt(target.x, target.y)
        is ActionCommandMapper.Target.TypeInto -> executor.coveredAt(target.x, target.y)
        else -> false
    }

    /** The control the tap lands on: the button around a label, when the label itself is not one. */
    private fun aimedAt(target: ActionCommandMapper.Target, step: ActStep, view: SnapshotView): ViewElement? {
        val id = when (target) {
            is ActionCommandMapper.Target.Tap -> target.elementId
            is ActionCommandMapper.Target.LongPress -> target.elementId
            is ActionCommandMapper.Target.TypeInto -> target.elementId
            is ActionCommandMapper.Target.Slide -> target.row.id
            is ActionCommandMapper.Target.Wheel -> target.wheel.id
            else -> return null
        }
        return view.element(id ?: step.elementId)
    }

    private fun perform(target: ActionCommandMapper.Target, step: ActStep, fresh: SnapshotView, pending: () -> Boolean, done: (Outcome, String?) -> Unit) {
        val plain: (Outcome) -> Unit = { done(it, null) }
        when (target) {
            is ActionCommandMapper.Target.Tap -> {
                ui.ripple(target.x, target.y)
                executor.tap(target.x, target.y, plain)
            }
            is ActionCommandMapper.Target.LongPress -> {
                ui.ripple(target.x, target.y)
                executor.longPress(target.x, target.y, plain)
            }
            is ActionCommandMapper.Target.TypeInto -> {
                ui.ripple(target.x, target.y)
                executor.tap(target.x, target.y) { focused ->
                    if (!pending()) return@tap
                    if (focused != Outcome.DONE) done(focused, "focus_failed") else executor.typeText(target.text, plain)
                }
            }
            is ActionCommandMapper.Target.Swipe -> executor.swipe(target.x1, target.y1, target.x2, target.y2, plain)
            ActionCommandMapper.Target.Back -> executor.globalBack(plain)
            ActionCommandMapper.Target.Home -> executor.globalHome(plain)
            is ActionCommandMapper.Target.OpenApp -> if (openedByUser(step)) {
                opener?.begin(target.packageName, step.label, done)
            } else {
                done(if (launcher.openApp(target.packageName)) Outcome.DONE else Outcome.REFUSED, "open_app_failed")
            }
            is ActionCommandMapper.Target.OpenIntent ->
                done(if (launcher.openIntent(target.spec)) Outcome.DONE else Outcome.REFUSED, "open_intent_failed")
            is ActionCommandMapper.Target.Torch -> torch.set(target.on) { changed ->
                done(if (changed) Outcome.DONE else Outcome.REFUSED, "torch_not_confirmed")
            }
            is ActionCommandMapper.Target.AwaitTorch -> executor.awaitTorch(target.on, plain)
            is ActionCommandMapper.Target.Slide -> executor.slide(target.row, target.up, plain)
            is ActionCommandMapper.Target.Wheel -> executor.awaitWheel(target.wheel, target.want, plain)
            is ActionCommandMapper.Target.Wait -> timers += scheduler.post(target.millis) { done(Outcome.DONE, null) }
            is ActionCommandMapper.Target.NeedsGrounding -> {
                if (!visionConsent) {
                    done(Outcome.REFUSED, "vision_no_consent")
                    return
                }
                grounder.ground(target.description, fresh) { point ->
                    if (!pending()) return@ground
                    if (point == null) {
                        // Nothing was touched: the server may try another way.
                        done(Outcome.INVALID, "vision_not_grounded")
                        return@ground
                    }
                    // Looking took seconds: the point only counts on the screen it was found on.
                    val live = screen.capture()
                    if (live == null || !executor.canControl() || live.sensitive || live.packageName != fresh.packageName || live.signature != fresh.signature) {
                        done(Outcome.INVALID, "vision_screen_changed")
                        return@ground
                    }
                    when (val t = ActionCommandMapper.resolveVisionPoint(point.first, point.second, live)) {
                        is ActionCommandMapper.Target.Tap -> {
                            // A coordinate alone is never permission to press. Resolve a unique
                            // live control and repeat the same policy as for a named tap.
                            val hit = live.elements.singleOrNull { el ->
                                val bounds = el.boundsNorm
                                el.visible && el.clickable && point.first in bounds[0]..bounds[2] &&
                                    point.second in bounds[1]..bounds[3]
                            }
                            if (hit == null || !hit.enabled || hit.isEditable ||
                                LocalActionSafety.check(step.copy(action = StepAction.TAP, elementId = hit.id), live)
                                    != LocalActionSafety.Verdict.Allow
                            ) {
                                done(Outcome.REFUSED, "vision_unverified_button")
                                return@ground
                            }
                            if (covered(t) || !pending()) {
                                done(Outcome.INVALID, "target_covered")
                                return@ground
                            }
                            ui.ripple(t.x, t.y)
                            executor.tap(t.x, t.y, plain)
                        }
                        is ActionCommandMapper.Target.Reject -> done(Outcome.REFUSED, "vision_${t.reason}")
                        else -> done(Outcome.REFUSED, "vision_unexpected")
                    }
                }
            }
            is ActionCommandMapper.Target.Reject -> done(Outcome.INVALID, target.reason)
        }
    }

    /** Sends the result with a fresh screen, after the screen has had a moment to settle. */
    private fun finish(cmd: ActCommand, outcome: Outcome, executed: Int, reason: String?, confirm: ConfirmAnswer? = null) {
        if (state == State.STOPPED) return
        cancelTimers()
        state = State.AWAITING_SERVER
        val myEpoch = epoch
        // The user tapped something else: its page needs the same moment to open.
        val settles = executed > 0 || (guided && reason == GuideExecutor.USER_TAPPED_OTHER)
        val since = scheduler.nowMs()
        val before = sentView.takeIf { cmd.steps.getOrNull(executed - 1)?.action in CHANGES_PAGE }
        var looks = 0
        var readMs = 0L
        fun send(looksLeft: Int, last: SnapshotView? = null) {
            if (myEpoch != epoch || state != State.AWAITING_SERVER) return
            if (userIsAnswering { send(looksLeft) }) return
            val from = scheduler.nowMs()
            val view = if (guided) usableScreen() else screen.capture()
            looks++
            readMs += scheduler.nowMs() - from
            if (view?.sensitive == true) return fail("sensitive_screen")
            if (view == null && (looksLeft > 0 || guided)) {
                // The step opened another app and its window is not up yet.
                timers += scheduler.post(LOOK_AGAIN_MS) { send(looksLeft - 1) }
                return
            }
            if (view == null && executor.userIsInSaarthi()) {
                // A card with a question would lie over the page where the new wish is being typed.
                stop()
                return
            }
            if (settles && view != null && !PageSettled.ready(last, view, before, scheduler.nowMs() - since)) {
                timers += scheduler.post(PageSettled.NEXT_LOOK_MS) { send(looksLeft, view) }
                return
            }
            if (view != null) sentView = view
            val msg = JSONObject()
                .put("type", "action_result")
                .put("seq", nextSeq())
                .put("run_id", cmd.runId)
                .put("command_id", cmd.commandId)
                .put("outcome", outcome.name)
                .put("executed", executed)
                .put("reason_code", reason ?: JSONObject.NULL)
                .put("confirm", confirm?.wire ?: JSONObject.NULL)
                .put("screen", view?.let(::wireScreen) ?: JSONObject.NULL)
            if (pausedMs > 0) msg.put("paused_ms", pausedMs)
            pausedMs = 0
            results[cmd.commandId] = msg
            if (results.size > MAX_REMEMBERED) results.remove(results.keys.first())
            currentCommandId = null
            link.send(msg)
            armServerTimeout()
            log(
                "action_result_sent",
                mapOf("outcome" to outcome.name, "executed" to executed, "reason" to reason, "looks" to looks, "read_ms" to readMs),
            )
        }
        if (settles) timers += scheduler.post(PageSettled.FIRST_LOOK_MS) { send(LOOKS) } else send(0)
    }

    /**
     * True while a question of Android is in front ("Allow location?"): it is left to the user, and
     * [again] runs after it is gone and the app had a moment to draw. After [ANSWER_LIMIT_MS] the run
     * goes on as for any other window it may not touch.
     */
    private fun userIsAnswering(again: () -> Unit): Boolean {
        val now = scheduler.nowMs()
        val since = answeringSinceMs
        if (guided || !executor.userMustAnswer()) {
            if (since == null) return false
            answeringSinceMs = null
            pausedMs += now - since
            log("action_question_answered", mapOf("ms" to now - since))
            timers += scheduler.post(SETTLE_MS, again)
            return true
        }
        if (since == null) {
            answeringSinceMs = now
            ui.userAnswers()
        } else if (now - since >= ANSWER_LIMIT_MS) {
            return false
        }
        timers += scheduler.post(LOOK_AGAIN_MS, again)
        return true
    }

    private fun onDone(done: ActDone) {
        if (state == State.STOPPED || state == State.IDLE || state == State.DONE) return
        if (runId != null && done.runId.isNotEmpty() && done.runId != runId) return
        if (runId == null) runId = done.runId.ifEmpty { null }
        epoch++
        cancelTimers()
        state = State.DONE
        releaseInputs()
        prompter.dismiss()
        ui.done(done)
        log("action_done", mapOf("outcome" to done.outcome, "reason" to done.reasonCode))
    }

    private fun armServerTimeout() {
        sentAtMs = scheduler.nowMs()
        val myEpoch = epoch
        val myWait = ++waits // a timer of an earlier wait must not speak in this one
        fun waitsStill() = myWait == waits && myEpoch == epoch && state == State.AWAITING_SERVER
        timers += scheduler.post(WAITING_MS) { if (waitsStill()) ui.waiting() }
        timers += scheduler.post(SPOKEN_WAITING_MS) { if (waitsStill()) ui.stillWaiting() }
        timers += scheduler.post(SERVER_TIMEOUT_MS) {
            if (myEpoch == epoch && state == State.AWAITING_SERVER) {
                fail("server_timeout")
            }
        }
    }

    private fun cancelTimers() {
        timers.forEach { it() }
        timers.clear()
    }

    private fun reset() {
        epoch++
        cancelTimers()
        results.clear()
        confirmed.clear()
        runId = null
        currentCommandId = null
        sentView = null
        answeringSinceMs = null
        coveredSinceMs = null
        pausedMs = 0
    }

    companion object {
        const val CONFIRM_TIMEOUT_MS = 20_000L
        const val STEP_TIMEOUT_MS = 6_000L

        /** Reading the screen, blurring it and Gemini's answer (the phone waits up to 16 s for that). */
        const val VISION_STEP_TIMEOUT_MS = 24_000L
        private const val GUIDE_POLL_MS = 1_000L
        const val STEP_GAP_MS = 350L
        /** Extra looks for a screen that cannot be read yet, about two seconds in all. */
        const val LOOKS = 6
        const val LOOK_AGAIN_MS = 300L
        const val SETTLE_MS = 700L

        /** How long a question of Android may stay open before the run ends. */
        const val ANSWER_LIMIT_MS = 90_000L

        /** Android takes a notification away after about five seconds. */
        const val COVER_LIMIT_MS = 7_000L

        /** Steps that should change the page; for the others an unchanged page is an answer. */
        private val CHANGES_PAGE = setOf(
            StepAction.TAP, StepAction.LONG_PRESS, StepAction.OPEN_APP, StepAction.OPEN_INTENT, StepAction.BACK,
        )
        const val SERVER_TIMEOUT_MS = 30_000L
        const val WAITING_MS = 3_500L
        private const val MAX_APP_NAME = 60
        const val SPOKEN_WAITING_MS = 6_000L
        /** Intents that only fill something in: the user is asked before it is sent or saved. */
        private val ASKS_LATER = setOf("SEND_TEXT", "OPEN_CALENDAR_EVENT")
        private const val SETTINGS_PACKAGE = "com.android.settings"

        /** Stands for a screen that was not read. It shows nothing and allows nothing. */
        private const val UNREAD = "unread"
        private const val PREPARE_POLL_MS = 200L
        private const val PREPARE_TIMEOUT_MS = 4_000L
        private const val MAX_REMEMBERED = 32

        private val STOPPED = mapOf(
            "en" to "Stopped.",
            "ta" to "நிறுத்திவிட்டேன்.",
            "ta_mixed" to "Niruthitten.",
            "hi" to "रोक दिया।",
            "kn" to "ನಿಲ್ಲಿಸಿದೆ.",
            "te" to "ఆపేశాను.",
            "ml" to "നിർത്തി.",
        )

        fun stoppedText(language: String): String = STOPPED[language] ?: STOPPED.getValue("en")
    }
}
