package ai.saarthi.action

import ai.saarthi.action.core.ActDone
import ai.saarthi.action.core.ActionExecutor
import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.ActionRunCore
import ai.saarthi.action.core.ActionUi
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.Scheduler
import ai.saarthi.action.core.SnapshotView
import ai.saarthi.action.core.ViewElement
import ai.saarthi.action.exec.AndroidIntentLauncher
import ai.saarthi.mode.CapturedScreen
import ai.saarthi.mode.ModeHost
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.Log
import androidx.core.content.edit
import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalDate
import java.time.ZoneId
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

/** Main-thread [Scheduler] for the run core. */
class HandlerScheduler(private val handler: Handler) : Scheduler {
    override fun nowMs(): Long = SystemClock.uptimeMillis()

    override fun post(delayMs: Long, block: () -> Unit): () -> Unit {
        val r = Runnable(block)
        handler.postDelayed(r, delayMs)
        return { handler.removeCallbacks(r) }
    }
}

/**
 * Keeps Saarthi's own Stop button out of the way: a tap that would land on it first moves the
 * button to the other side and waits two frames.
 */
class AvoidOverlayExecutor(
    private val inner: ActionExecutor,
    private val overlay: () -> ActionOverlay?,
    private val handler: Handler,
) : ActionExecutor by inner {
    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) = clear(x, y) { inner.tap(x, y, done) }

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) = clear(x, y) { inner.longPress(x, y, done) }

    override fun key(key: ActionKey, done: (Outcome) -> Unit) = inner.key(key, done)

    private fun clear(x: Float, y: Float, then: () -> Unit) {
        val o = overlay()
        if (o == null || !o.stopCovers(x, y)) {
            then()
            return
        }
        o.moveStopAside()
        handler.postDelayed(then, 120)
    }
}

/**
 * One "Do it for me" run on the phone: wires [ActionRunCore] to the screen, the overlay, speech,
 * the intent launcher and the backend. Logs reason codes only.
 */
class ActionSessionController(private val host: ModeHost, baseExecutor: ActionExecutor) {
    private val service = host.service
    private val main = Handler(Looper.getMainLooper())
    private var overlay: ActionOverlay? = null
    private var link: ActionBackendLink? = null
    private var core: ActionRunCore? = null
    private var language = "en"
    private val executor = AvoidOverlayExecutor(baseExecutor, { overlay }, main)

    val running: Boolean
        get() = core?.state.let {
            it == ActionRunCore.State.AWAITING_SERVER || it == ActionRunCore.State.CONFIRMING ||
                it == ActionRunCore.State.EXECUTING
        }

    fun start(args: Map<String, Any?>): Boolean {
        if (!ActionConsent.granted(service)) return false
        val goal = (args["goal"] as? String)?.trim()?.take(400).orEmpty()
        val backendUrl = args["backendUrl"] as? String
        val jwt = args["deviceJwt"] as? String
        if (goal.isEmpty() || backendUrl.isNullOrBlank() || jwt.isNullOrBlank()) return false
        language = (args["language"] as? String)?.ifBlank { null } ?: host.language
        val visionConsent = args["visionConsent"] == true
        stop(silent = true)

        val ov = ActionOverlay(service, language) { main.post { core?.stop() } }
        overlay = ov
        val seq = AtomicInteger(0)
        val l = ActionBackendLink(
            baseUrl = backendUrl,
            deviceJwt = jwt,
            onMessage = { msg -> main.post { core?.onServerMessage(msg) } },
            onFailure = { code -> main.post { log("action_link_failure", mapOf("reason" to code)) } },
        )
        link = l
        val c = ActionRunCore(
            executor = executor,
            screen = { host.captureScreen()?.let(::toView) },
            link = { l.send(it) },
            prompter = ov,
            ui = Ui(),
            launcher = AndroidIntentLauncher(service),
            scheduler = HandlerScheduler(main),
            nextSeq = { seq.incrementAndGet() },
            teachBack = { steps, lang -> host.startGuidedReplay(guideSteps(steps), lang, "") },
            log = ::log,
        )
        core = c
        ov.showRun("")
        val zone = ZoneId.systemDefault()
        val offsetMinutes = zone.rules.getOffset(java.time.Instant.now()).totalSeconds / 60
        l.open(uiLocale = "${if (language == "ta_mixed") "ta" else language}-IN") { ok ->
            main.post {
                if (core !== c) return@post
                if (!ok) {
                    Ui().failed("network")
                    return@post
                }
                c.start(goal, language, visionConsent, LocalDate.now(zone).toString(), offsetMinutes)
            }
        }
        return true
    }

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

    fun steer(text: String) = core?.steer(text)

    fun teachBack() = core?.requestTeachBack()

    private inner class Ui : ActionUi {
        override fun acting(caption: String, speech: String) {
            overlay?.showRun(caption)
            if (speech.isNotBlank()) host.speak(speech)
        }

        override fun ripple(x: Float, y: Float) {
            overlay?.ripple(x, y)
        }

        override fun done(done: ActDone) {
            overlay?.hideAll()
            if (done.speechText.isNotBlank()) host.speak(done.speechText)
            // Kept open for a while so "Show me how I did that" can still ask for the replay.
            closeLinkLater(TEACH_BACK_WINDOW_MS)
        }

        override fun stopped(speech: String) {
            overlay?.hideAll()
            host.speak(speech)
            // Give the STOP message a moment to leave before the link closes.
            closeLinkLater(3_000)
        }

        override fun failed(reasonCode: String) {
            overlay?.hideAll()
            host.speak(FAILED[language] ?: FAILED.getValue("en"))
            closeLinkLater(1_000)
            log("action_failed", mapOf("reason" to reasonCode))
        }
    }

    private fun toView(c: CapturedScreen): SnapshotView = SnapshotView(
        snapshotId = c.snapshot.snapshotId,
        packageName = c.snapshot.packageName,
        elements = c.snapshot.elements.map { e ->
            ViewElement(
                id = e.id,
                role = e.role,
                text = e.text,
                desc = e.contentDesc,
                clickable = e.clickable,
                visible = e.visible,
                boundsNorm = e.boundsNorm,
                clickableAncestorId = e.clickableAncestorId,
                scrollable = e.scrollable,
                checked = e.checked,
            )
        },
        screenWidth = c.screenWidth,
        screenHeight = c.screenHeight,
        capturedAtMs = SystemClock.uptimeMillis(),
        sensitive = c.sensitive || c.snapshot.isSensitive,
        sensitiveReason = c.sensitiveReason,
        signature = c.snapshot.signature,
        imeVisible = c.snapshot.imeVisible,
    )

    /** Teach-back steps in the guide's step format: the user taps each one; nothing is automated. */
    private fun guideSteps(steps: JSONArray): String {
        val out = JSONArray()
        for (i in 0 until steps.length()) {
            val s = steps.optJSONObject(i) ?: continue
            val label = s.optString("label").ifBlank { continue }
            out.put(
                JSONObject()
                    .put("step_id", "tb${i + 1}")
                    .put("caption_text", s.optString("caption_text").ifBlank { label })
                    .put("speech_text", s.optString("speech_text").ifBlank { label })
                    .put("labels", JSONArray().put(label)),
            )
        }
        return out.toString()
    }

    private fun log(event: String, fields: Map<String, Any?>) {
        Log.i(TAG, "$event ${fields.entries.joinToString(" ") { "${it.key}=${it.value}" }}")
    }

    private companion object {
        const val TAG = "SaarthiAction"
        const val TEACH_BACK_WINDOW_MS = 120_000L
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
