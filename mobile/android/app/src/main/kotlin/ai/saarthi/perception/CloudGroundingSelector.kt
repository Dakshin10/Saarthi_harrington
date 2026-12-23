package ai.saarthi.perception

import ai.saarthi.net.model.TargetSpecDto
import ai.saarthi.perception.privacy.ProvenanceJson
import ai.saarthi.perception.privacy.ScreenRiskClassifier
import ai.saarthi.overlay.CardPlacement
import org.json.JSONArray
import org.json.JSONObject

/**
 * Gemini visual grounding — Level 3 of perception, beside [CloudVisionSelector] in the same slot
 * ([PerceptionCoordinator.CloudSelectionStage]).
 *
 * Gemini-primary (D15): with [PerceptionCoordinator] in cloud-primary mode this stage runs on every eligible
 * observation, and the upload is the WHOLE redacted frame, so the model can locate targets the phone has no
 * candidate for (unlabelled icons, image controls). Device candidates are optional: they travel as numbered
 * marks and let fusion prefer device geometry.
 *
 * Same privacy path as cloud selection: [CloudVisionGate] pre-check, [ScreenshotRedactor] (fail-closed),
 * final gate with consent re-read, then one upload of the redacted frame. The server returns a named target
 * (name, type, description, normalized box, confidence) or, when ambiguous, named alternatives. Each reply
 * must echo this observation and the SHA-256 of the exact image sent. [GroundingFusion] maps boxes to the
 * screen and fuses them with device evidence. The result is
 * a perception proposal only: it still goes through [GuidanceVisualPolicy] and [CandidateValidator] against
 * a fresh observation before a ring is drawn, and Saarthi never taps it.
 *
 * When the server has no grounding provider (or the call fails in transport), [fallback] (usually
 * [CloudVisionSelector]) gets the turn. Every other failure returns null (defer to local / ask the user).
 * Blocking (network): call from a worker thread.
 */
class CloudGroundingSelector(
    private val fused: EvidenceFuser.Fused,
    private val frame: PixelFrame?,
    private val ocrEngine: OcrEngine?,
    private val ocrResult: OcrResult?,
    private val protectedBoxesPx: List<CardPlacement.RectF>,
    private val gateInputs: () -> CloudVisionGate.Inputs,
    private val consentStillGranted: () -> Boolean,
    /** Live screen right before transmission (Selective Cloud Vision); see [CloudVisionGate.finalCheck]. */
    private val liveScreen: () -> CloudVisionGate.LiveScreen,
    private val transport: VisionGroundTransport,
    private val context: TaskContext,
    private val maxCandidates: Int = 40,
    private val fallback: PerceptionCoordinator.CloudSelectionStage? = null,
    private val onOutcome: (String) -> Unit = {},
    private val onGuidance: (VisionGroundReply) -> Unit = {},
    /** Accessibility checked state of a device control (null: not checkable, or no device node). */
    private val deviceChecked: (PerceptionCandidate) -> Boolean? = { null },
    /** State-aware decision for this observation (see [VisualStateGate]); called before the method returns. */
    private val onStateDecision: (VisualStateGate.Decision) -> Unit = {},
) : PerceptionCoordinator.CloudSelectionStage {

    /** What the user asked for and where they are in it. Text only; no geometry. */
    data class TaskContext(
        val taskKey: String,
        val task: String,
        val language: String,
        val appPackage: String?,
        val completedSteps: List<String> = emptyList(),
        /** What finishing the task looks like, when the plan says so. */
        val successCriteria: String? = null,
        /** The last instruction Saarthi gave for this task (spoken and shown). */
        val lastInstruction: String? = null,
        /** The control that instruction pointed at, by name. */
        val lastTarget: String? = null,
        /** The screen changed since that instruction: the user did something. */
        val userActed: Boolean = false,
    ) {
        companion object {
            /** The task in the user's own words; without them, where the plan's last step leads. */
            fun taskFrom(userRequest: String, stepCaptions: List<String>): String =
                userRequest.trim().ifEmpty { stepCaptions.lastOrNull().orEmpty() }
        }
    }

    override fun select(spec: TargetSpecDto, local: PerceptionResolution, observation: ObservationId): PerceptionResolution? {
        val goal = (spec.labels + spec.textAny + spec.descAny).firstOrNull { it.isNotBlank() }?.trim()?.take(200)
        val pool = fused.candidates
            .filter { it.visible && it.isHighlightable && BoxMath.isValid(it.boundsPx) && it.observation == fused.observation }
            .sortedByDescending { it.localConfidence }
            .take(maxCandidates)
        // No device candidate is fine: Gemini locates the target on the whole redacted frame.
        if (observation != fused.observation) return outcome("stale_observation")

        val inputs = gateInputs()
        val pre = CloudVisionGate.preCheck(inputs)
        if (pre is CloudVisionGate.Decision.Denied) return outcome("gate_${pre.reason.name.lowercase()}")
        val f = frame ?: return outcome("no_frame")
        val redaction = ScreenshotRedactor.redact(
            f, ocrEngine, ocrResult, pool, protectedBoxesPx, plan = inputs.screenPolicy?.plan, fullFrame = true,
        )
        val final = CloudVisionGate.finalCheck(inputs, redaction, consentStillGranted, liveScreen)
        if (final is CloudVisionGate.Decision.Denied) {
            val why = if (redaction is ScreenshotRedactor.Result.Blocked) "redaction_${redaction.reason.name.lowercase()}" else "gate_${final.reason.name.lowercase()}"
            return outcome(why)
        }
        redaction as ScreenshotRedactor.Result.Redacted
        val crop = redaction.cropDisplayPx ?: return outcome("no_crop_transform")

        val byId = pool.associateBy { it.id }
        val key = CloudVisionSelector.observationKey(observation)
        val payload = VisionGroundPayload(
            observationId = key,
            context = context,
            stepGoal = goal,
            candidates = redaction.marks.map { m ->
                val c = byId.getValue(m.candidateId)
                VisionSelectPayload.Candidate(m.candidateId, m.number, kindOf(c), a11yLabel(c))
            },
            crop = redaction,
            screenPolicy = inputs.screenPolicy,
        )
        val reply = try {
            transport.ground(payload)
        } catch (e: Exception) {
            null
        }
        if (reply == null) {
            if (!serverAllowsFallback) return unavailable("transport_failed")
            return fallbackOr(spec, local, observation, "transport_failed")
        }
        // The server says whether any other provider may stand in for Gemini (off on the demo path).
        serverAllowsFallback = reply.fallbackAllowed
        if (reply.reason in FALLBACK_REASONS) {
            if (!reply.fallbackAllowed) return unavailable("ground_${reply.reason}")
            return fallbackOr(spec, local, observation, "ground_${reply.reason}")
        }
        if (reply.observationId != key) return outcome("stale_reply")
        // Bound to the exact bytes sent: an answer about any other image is dropped.
        if (reply.sentImageSha256 == null || reply.imageSha256 != reply.sentImageSha256) return outcome("stale_reply_image")
        onGuidance(reply)
        val decision = when {
            // A status icon or label is never offered as something to tap (the server checks this too).
            reply.status == "target_found" && reply.target != null && reply.target.actionable ->
                fuse(reply.target, redaction, crop, byId, observation)
            reply.status == "ambiguous" -> resolveAlternatives(reply.alternatives, redaction, crop, byId, observation)
            else -> null
        }
        // State-aware gate: Gemini's state reading against the device's own checked state for the same control.
        val stateControl = (decision as? GroundingFusion.Decision.Accepted)?.candidate
            ?: reply.stateTarget?.let { st -> (fuse(st, redaction, crop, byId, observation) as? GroundingFusion.Decision.Accepted)?.candidate }
        val checked = stateControl?.takeIf { it.hasDeviceGeometry && !it.isModelOnlyGeometry }?.let(deviceChecked)
        val gate = VisualStateGate.decide(reply, checked)
        if (gate !is VisualStateGate.Decision.Highlight) {
            onStateDecision(gate)
            return outcome(
                when (gate) {
                    is VisualStateGate.Decision.Satisfied -> if (gate.verifiedAfterAction) "stategate_verified_complete" else "stategate_already_satisfied"
                    is VisualStateGate.Decision.Inform -> "stategate_inform_${gate.reason}"
                    is VisualStateGate.Decision.Suppress -> if (decision == null) "ground_${reply.status}" else "stategate_${gate.reason}"
                    is VisualStateGate.Decision.Unavailable -> "ground_${gate.reason}_no_fallback"
                    VisualStateGate.Decision.Highlight -> "unreachable"
                },
            )
        }
        return when (decision) {
            null -> outcome("ground_${reply.status}")
            is GroundingFusion.Decision.Rejected -> outcome("fusion_${decision.rule}")
            is GroundingFusion.Decision.Accepted -> {
                if (VisualStateGate.tapWouldReverse(reply, checked)) {
                    onStateDecision(VisualStateGate.Decision.Suppress("tap_would_reverse_state"))
                    return outcome("stategate_tap_would_reverse_state")
                }
                onOutcome("ground_${decision.rule}")
                PerceptionResolution(
                    status = PerceptionResolution.Status.RESOLVED,
                    target = decision.candidate,
                    level = PerceptionResolution.Level.CLOUD_VISION,
                    reason = "ground_${decision.rule}",
                )
            }
        }
    }

    private fun fuse(
        t: VisionGroundTarget,
        redaction: ScreenshotRedactor.Result.Redacted,
        crop: CardPlacement.RectF,
        byId: Map<String, PerceptionCandidate>,
        observation: ObservationId,
    ): GroundingFusion.Decision {
        val boxImg = GroundingFusion.normalizedToImage(t.box, redaction.width, redaction.height)
            ?: return GroundingFusion.Decision.Rejected("bad_box")
        val boxDisplay = GroundingFusion.imageToDisplay(boxImg, redaction.width, redaction.height, crop)
            ?: return GroundingFusion.Decision.Rejected("bad_box")
        return GroundingFusion.decide(
            GroundingFusion.ModelTarget(t.box, t.confidence, t.candidateId?.takeIf { it in byId }),
            boxDisplay,
            fused.candidates,
            observation,
        )
    }

    /**
     * The model saw several plausible targets. Accept only when every alternative that survives fusion lands
     * on the SAME device control (for example an icon and its label inside one row); otherwise it stays
     * ambiguous and nothing is highlighted. A model-only alternative never breaks a tie.
     */
    private fun resolveAlternatives(
        alternatives: List<VisionGroundTarget>,
        redaction: ScreenshotRedactor.Result.Redacted,
        crop: CardPlacement.RectF,
        byId: Map<String, PerceptionCandidate>,
        observation: ObservationId,
    ): GroundingFusion.Decision {
        val accepted = alternatives.map { fuse(it, redaction, crop, byId, observation) }
            .filterIsInstance<GroundingFusion.Decision.Accepted>()
        if (accepted.isEmpty()) return GroundingFusion.Decision.Rejected("ambiguous")
        if (accepted.any { it.candidate.isModelOnlyGeometry }) return GroundingFusion.Decision.Rejected("ambiguous")
        val ids = accepted.map { it.candidate.id }.toSet()
        if (ids.size != 1) return GroundingFusion.Decision.Rejected("ambiguous")
        val best = accepted.maxByOrNull { it.candidate.modelSelectionConfidence ?: 0f }!!
        return GroundingFusion.Decision.Accepted(best.candidate, "alternatives_agree")
    }

    private fun fallbackOr(spec: TargetSpecDto, local: PerceptionResolution, observation: ObservationId, why: String): PerceptionResolution? {
        onOutcome(why)
        return fallback?.select(spec, local, observation)
    }

    private fun outcome(reason: String): PerceptionResolution? {
        onOutcome(reason)
        return null
    }

    /** Gemini-only path: no fallback, no guess. The caller clears any vision ring and tells the user. */
    private fun unavailable(reason: String): PerceptionResolution? {
        onStateDecision(VisualStateGate.Decision.Unavailable(reason))
        return outcome("${reason}_no_fallback")
    }

    private fun kindOf(c: PerceptionCandidate): String = when {
        EvidenceSource.ACCESSIBILITY in c.sources -> "accessibility"
        EvidenceSource.LOCAL_VISION in c.sources || EvidenceSource.LOCAL_LEARNED_DETECTOR in c.sources -> "visual"
        else -> "ocr"
    }

    /** Only accessibility labels travel as text (already through Redactor). OCR text never does. */
    private fun a11yLabel(c: PerceptionCandidate): String? =
        if (EvidenceSource.ACCESSIBILITY in c.sources) {
            c.provenance.firstOrNull { it.source == EvidenceSource.ACCESSIBILITY }?.text?.take(80)
        } else {
            null
        }

    companion object {
        /**
         * The server cannot ground for this user: let the candidate-selection path try. consent_outdated =
         * the user agreed to an older disclosure that covers candidate selection but not grounding.
         */
        /** Gemini could not answer (not configured, down, timed out): the Groq candidate selector gets the turn. */
        /**
         * Last server word on fallback (process-wide). Starts true; the first reply from a Gemini-only
         * server sets it false, so later transport failures are reported, not handed to another provider.
         * The server's /vision/select also refuses with `fallback_disabled`, so this is defence in depth.
         */
        @Volatile
        var serverAllowsFallback: Boolean = true

        val FALLBACK_REASONS = setOf(
            "provider_not_configured", "model_unavailable", "sdk_missing", "consent_outdated",
            "timeout", "provider_unavailable", "rate_limited", "provider_http_error", "network_error",
        )
    }
}

/** What the phone sends to POST /v1/sessions/{id}/vision/ground (image encoded by the transport). */
data class VisionGroundPayload(
    val observationId: String,
    val context: CloudGroundingSelector.TaskContext,
    val stepGoal: String?,
    val candidates: List<VisionSelectPayload.Candidate>,
    val crop: ScreenshotRedactor.Result.Redacted,
    val screenPolicy: ScreenRiskClassifier.Result? = null,
    val sensitiveScreen: Boolean = false,
    val secureWindow: Boolean = false,
)

data class VisionGroundTarget(
    val box: GroundingFusion.NormalizedBox,
    val confidence: Float,
    val candidateId: String?,
    val elementType: String,
    /** Semantic name ("Wi-Fi icon"); diagnostics and speech only, never a tap instruction. */
    val name: String? = null,
    val description: String? = null,
    /** False for a status indicator or a label: something to look at, never to tap. */
    val actionable: Boolean = true,
)

/** Gemini's reading of one control's state. `observedState` is UNKNOWN unless confident and evidenced (server). */
data class VisionStateAssessment(
    val subject: String?,
    val targetHoldsState: Boolean,
    val observedState: String,
    val stateConfidence: Float,
    val evidence: List<String> = emptyList(),
)

data class VisionGroundReply(
    val status: String,
    val reason: String,
    val observationId: String,
    val target: VisionGroundTarget?,
    val instruction: String?,
    val expectedNextState: String?,
    val taskComplete: Boolean,
    val needsResearch: Boolean,
    /** Other plausible targets (status `ambiguous`, or runners-up). Each passed the same strict parse. */
    val alternatives: List<VisionGroundTarget> = emptyList(),
    /** SHA-256 of the image the server analysed (echoed by the server). */
    val imageSha256: String? = null,
    /** SHA-256 of the image this phone sent (set by the transport). Must equal [imageSha256]. */
    val sentImageSha256: String? = null,
    val understoodGoal: String? = null,
    /** ON, OFF or NONE (the goal is not a two-state setting). */
    val desiredState: String = "NONE",
    /** TAP, a gesture (SWIPE_DOWN_FROM_TOP, SCROLL_DOWN, GO_BACK, ...) or NONE. */
    val nextAction: String = "NONE",
    val stateAssessment: VisionStateAssessment? = null,
    /** ALREADY_SATISFIED, ACTION_REQUIRED, NEEDS_CLARIFICATION, BLOCKED, VERIFIED_COMPLETE; null if never analysed. */
    val outcome: String? = null,
    val requiresUserAction: Boolean = false,
    /** The control whose state was read when no tap is asked for. Evidence only: never highlighted as a tap. */
    val stateTarget: VisionGroundTarget? = null,
    /** Which provider produced this reply (attribution only, e.g. "gemini"). */
    val provider: String? = null,
    /** False on the Gemini-only path: the phone must not hand the turn to another provider. */
    val fallbackAllowed: Boolean = true,
    /**
     * Where this observation leaves the task (see [ai.saarthi.session.ProgressPolicy]): SAME_STEP,
     * ACTION_IN_PROGRESS, EXPECTED_PROGRESS, GOAL_ACHIEVED, ALTERNATE_VALID_ROUTE, NEEDS_GUIDANCE,
     * NEEDS_CLARIFICATION, BLOCKED_BY_PRIVACY or RECOVERABLE_ERROR; null when unknown.
     */
    val progress: String? = null,
    /** What on the screen proves the goal is reached (GOAL_ACHIEVED only). */
    val goalEvidence: List<String> = emptyList(),
    val promptVersion: String? = null,
)

fun interface VisionGroundTransport {
    /** Blocking. Null on any transport failure. */
    fun ground(payload: VisionGroundPayload): VisionGroundReply?
}

/** JSON shapes shared with backend `app/vision/gemini/schemas.py`. Pure (org.json), unit-tested. */
object VisionGroundProtocol {
    private val ID = Regex("^[A-Za-z0-9_\\-]{1,64}$")
    private val PKG = Regex("^[A-Za-z0-9_.]{1,128}$")
    private val STATUSES = setOf("target_found", "target_not_found", "ambiguous", "unsafe_screen", "analysis_failed", "refused")
    private val LANGS = setOf("en", "ta", "hi", "kn", "te", "ml")
    private val SHA256 = Regex("^[0-9a-f]{64}$")
    private val STATES = setOf("ON", "OFF", "PARTIALLY_ENABLED", "DISABLED", "UNAVAILABLE", "UNKNOWN")
    private val DESIRED = setOf("ON", "OFF", "NONE")
    private val ACTIONS = setOf(
        "TAP", "SWIPE_DOWN_FROM_TOP", "SWIPE_UP", "SWIPE_LEFT", "SWIPE_RIGHT", "SCROLL_DOWN", "SCROLL_UP",
        "GO_BACK", "GO_HOME", "TYPE_TEXT", "EXPLAIN", "NONE",
    )
    val PROGRESS = setOf(
        "SAME_STEP", "ACTION_IN_PROGRESS", "EXPECTED_PROGRESS", "GOAL_ACHIEVED", "ALTERNATE_VALID_ROUTE",
        "NEEDS_GUIDANCE", "NEEDS_CLARIFICATION", "BLOCKED_BY_PRIVACY", "RECOVERABLE_ERROR",
    )
    private val OUTCOMES = setOf("ALREADY_SATISFIED", "ACTION_REQUIRED", "NEEDS_CLARIFICATION", "BLOCKED", "VERIFIED_COMPLETE")
    const val MAX_ALTERNATIVES = 3
    const val MAX_EVIDENCE = 4

    fun requestJson(p: VisionGroundPayload, jpegBase64: String): JSONObject = JSONObject().apply {
        put("observation_id", p.observationId)
        put("task_key", p.context.taskKey)
        put("task", p.context.task.trim().take(200).ifBlank { p.stepGoal ?: "next step" })
        put("step_goal", p.stepGoal?.take(200) ?: JSONObject.NULL)
        put("language", if (p.context.language in LANGS) p.context.language else "en")
        put("app_package", p.context.appPackage?.takeIf { PKG.matches(it) } ?: JSONObject.NULL)
        put("completed_steps", JSONArray().apply { p.context.completedSteps.takeLast(12).forEach { put(it.take(120)) } })
        p.context.successCriteria?.trim()?.takeIf { it.isNotEmpty() }?.let { put("success_criteria", it.take(200)) }
        p.context.lastInstruction?.trim()?.takeIf { it.isNotEmpty() }?.let { put("last_instruction", it.take(200)) }
        p.context.lastTarget?.trim()?.takeIf { it.isNotEmpty() }?.let { put("last_target", it.take(80)) }
        put("user_acted", p.context.userActed)
        put("candidates", JSONArray().apply {
            p.candidates.forEach { c ->
                put(JSONObject().apply {
                    put("id", c.id)
                    put("mark", c.mark)
                    put("kind", c.kind)
                    put("label", c.label ?: JSONObject.NULL)
                })
            }
        })
        put("image_jpeg_base64", jpegBase64)
        put("image_width", p.crop.width)
        put("image_height", p.crop.height)
        put("redaction", ProvenanceJson.redaction(p.crop.attestation, p.observationId, jpegBase64))
        put("screen_policy", ProvenanceJson.screenPolicy(p.screenPolicy))
        put("sensitive_screen", p.sensitiveScreen)
        put("secure_window", p.secureWindow)
    }

    /** Strict: anything malformed is null (or a reply without a target). Never repairs a box. */
    fun parseReply(body: JSONObject): VisionGroundReply? {
        val status = body.optString("status", "")
        if (status !in STATUSES) return null
        val obs = body.optString("observation_id", "")
        if (obs.isBlank()) return null
        val target = if (status == "target_found") parseTarget(body.optJSONObject("target")) ?: return null else null
        return VisionGroundReply(
            status = status,
            reason = body.optString("reason", "unknown").take(64),
            observationId = obs,
            target = target,
            instruction = body.optStringOrNull("instruction")?.take(160),
            expectedNextState = body.optStringOrNull("expected_next_state")?.take(120),
            taskComplete = body.optBoolean("task_complete", false),
            needsResearch = body.optBoolean("needs_research", false),
            alternatives = body.optJSONArray("alternatives")?.let { arr ->
                (0 until minOf(arr.length(), MAX_ALTERNATIVES)).mapNotNull { parseTarget(arr.optJSONObject(it)) }
            }.orEmpty(),
            imageSha256 = body.optStringOrNull("image_sha256")?.takeIf { SHA256.matches(it) },
            understoodGoal = body.optStringOrNull("understood_goal")?.take(120),
            // Unknown enum values fall back to the safe default (no state claim, no action).
            desiredState = body.optStringOrNull("desired_state")?.takeIf { it in DESIRED } ?: "NONE",
            nextAction = body.optStringOrNull("next_action")?.takeIf { it in ACTIONS } ?: "NONE",
            stateAssessment = parseState(body.optJSONObject("state_assessment")),
            outcome = body.optStringOrNull("outcome")?.takeIf { it in OUTCOMES },
            requiresUserAction = body.optBoolean("requires_user_action", false),
            stateTarget = parseTarget(body.optJSONObject("state_target")),
            provider = body.optStringOrNull("provider")?.take(32),
            fallbackAllowed = body.optBoolean("fallback_allowed", true),
            progress = body.optStringOrNull("progress")?.takeIf { it in PROGRESS },
            goalEvidence = body.optJSONArray("goal_evidence")?.let { arr ->
                (0 until minOf(arr.length(), MAX_EVIDENCE)).mapNotNull { arr.optString(it, "").trim().take(80).ifEmpty { null } }
            }.orEmpty(),
            promptVersion = body.optStringOrNull("prompt_version")?.take(40),
        )
    }

    private fun parseState(s: JSONObject?): VisionStateAssessment? {
        if (s == null) return null
        val conf = s.optDouble("state_confidence", 0.0).toFloat().takeIf { !it.isNaN() && it in 0f..1f } ?: 0f
        val evidence = s.optJSONArray("evidence")?.let { arr ->
            (0 until minOf(arr.length(), MAX_EVIDENCE)).mapNotNull { arr.optString(it, "").trim().take(80).ifEmpty { null } }
        }.orEmpty()
        val observed = s.optStringOrNull("observed_state")?.takeIf { it in STATES } ?: "UNKNOWN"
        return VisionStateAssessment(
            subject = s.optStringOrNull("subject")?.take(80),
            targetHoldsState = s.optBoolean("target_holds_state", false),
            // A reading without evidence is not a reading.
            observedState = if (evidence.isEmpty()) "UNKNOWN" else observed,
            stateConfidence = conf,
            evidence = evidence,
        )
    }

    private fun parseTarget(t: JSONObject?): VisionGroundTarget? {
        if (t == null || t.optString("coordinate_space") != "normalized_0_1000") return null
        val b = t.optJSONObject("bounding_box") ?: return null
        fun coord(k: String): Int? = if (b.has(k) && !b.isNull(k)) b.optInt(k, -1).takeIf { it in 0..1000 } else null
        val box = GroundingFusion.NormalizedBox(
            coord("y_min") ?: return null,
            coord("x_min") ?: return null,
            coord("y_max") ?: return null,
            coord("x_max") ?: return null,
        )
        if (!box.isValid) return null
        val conf = t.optDouble("confidence", Double.NaN).toFloat()
        if (conf.isNaN() || conf !in 0f..1f) return null
        val cid = t.optStringOrNull("candidate_id")?.takeIf { ID.matches(it) }
        return VisionGroundTarget(
            box, conf, cid, t.optString("element_type", "other"),
            name = t.optStringOrNull("name")?.take(80),
            description = t.optStringOrNull("description")?.take(160),
            actionable = t.optBoolean("actionable", true),
        )
    }

    private fun JSONObject.optStringOrNull(k: String): String? =
        if (!has(k) || isNull(k)) null else optString(k, "").trim().ifEmpty { null }
}
