package ai.saarthi.perception

import ai.saarthi.perception.privacy.ScreenRiskClassifier

/**
 * Visual intelligence Phase 3 — phone-side decision to send (or not send) a redacted crop.
 *
 * Fails closed. The server repeats the consent, master-switch and redaction checks; this gate exists so
 * that nothing leaves the phone unless every local condition holds. Consent is re-read immediately
 * before transmission ([finalCheck]) so a just-revoked consent stops the upload.
 *
 * Selective Cloud Vision: the decision is per SCREEN. [Inputs.screenPolicy] (from ScreenRiskClassifier) must
 * be ALLOW_CLOUD or ALLOW_AFTER_REDACTION for the captured frame; anything else (or none) stays on the
 * phone. [finalCheck] also re-reads the live screen: if it changed since capture, or now shows a sensitive
 * interaction, this screenshot is dropped. No state carries over, so the next ordinary screen is allowed.
 */
object CloudVisionGate {

    data class Inputs(
        /** Cloud Vision consent (separate from Smart sight). */
        val consentGranted: Boolean,
        val consentDisclosureVersion: String?,
        /** Server master switch as last reported by GET /v1/vision/consent. */
        val serverCloudEnabled: Boolean,
        val sdkInt: Int,
        val sensitiveScreen: Boolean,
        val secureWindow: Boolean,
        val networkAvailable: Boolean,
        val taskEscalations: Int,
        val perTaskCap: Int = 3,
        /** Screen-level policy for the captured frame. Null = not classified = local only. */
        val screenPolicy: ScreenRiskClassifier.Result? = null,
    )

    /** The live screen right before transmission, compared with the captured frame. */
    enum class LiveScreen { SAME_SCREEN, CHANGED, SENSITIVE, UNKNOWN }

    enum class DenyReason {
        CONSENT_OFF, CLOUD_DISABLED, API_TOO_OLD, SENSITIVE_SCREEN, SECURE_WINDOW, OFFLINE, TASK_BUDGET,
        REDACTION_BLOCKED, CONSENT_REVOKED,
        SCREEN_UNCLASSIFIED, SCREEN_BLOCKED, SCREEN_UNCERTAIN, SCREEN_CHANGED, REDACTION_MISMATCH,
    }

    sealed interface Decision {
        object Allowed : Decision
        data class Denied(val reason: DenyReason) : Decision
    }

    /** Before capturing / redacting anything. */
    fun preCheck(i: Inputs): Decision = when {
        !i.consentGranted || i.consentDisclosureVersion.isNullOrBlank() -> Decision.Denied(DenyReason.CONSENT_OFF)
        !i.serverCloudEnabled -> Decision.Denied(DenyReason.CLOUD_DISABLED)
        !PixelFrame.screenshotsSupported(i.sdkInt) -> Decision.Denied(DenyReason.API_TOO_OLD)
        i.secureWindow -> Decision.Denied(DenyReason.SECURE_WINDOW)
        i.sensitiveScreen -> Decision.Denied(DenyReason.SENSITIVE_SCREEN)
        i.screenPolicy == null -> Decision.Denied(DenyReason.SCREEN_UNCLASSIFIED)
        i.screenPolicy.decision == ScreenRiskClassifier.Decision.BLOCK_CLOUD -> Decision.Denied(DenyReason.SCREEN_BLOCKED)
        !i.screenPolicy.decision.uploadable -> Decision.Denied(DenyReason.SCREEN_UNCERTAIN)
        !i.networkAvailable -> Decision.Denied(DenyReason.OFFLINE)
        i.taskEscalations >= i.perTaskCap -> Decision.Denied(DenyReason.TASK_BUDGET)
        else -> Decision.Allowed
    }

    /**
     * Immediately before transmission: redaction must have succeeded under the screen's own plan, the live
     * screen must still be the captured one and show no sensitive interaction, and consent must still be on.
     */
    fun finalCheck(
        i: Inputs,
        redaction: ScreenshotRedactor.Result,
        consentStillGranted: () -> Boolean,
        liveScreen: () -> LiveScreen,
    ): Decision {
        val pre = preCheck(i)
        if (pre is Decision.Denied) return pre
        if (redaction !is ScreenshotRedactor.Result.Redacted) return Decision.Denied(DenyReason.REDACTION_BLOCKED)
        val policy = i.screenPolicy ?: return Decision.Denied(DenyReason.SCREEN_UNCLASSIFIED)
        val wantMode = if (policy.plan != null) ScreenshotRedactor.MODE_PRIVATE_VALUES else ScreenshotRedactor.MODE_ALL_TEXT
        if (redaction.attestation.mode != wantMode) return Decision.Denied(DenyReason.REDACTION_MISMATCH)
        if (policy.decision == ScreenRiskClassifier.Decision.ALLOW_AFTER_REDACTION && redaction.attestation.regions.isEmpty()) {
            return Decision.Denied(DenyReason.REDACTION_MISMATCH)
        }
        when (liveScreen()) {
            LiveScreen.SAME_SCREEN -> Unit
            LiveScreen.SENSITIVE -> return Decision.Denied(DenyReason.SCREEN_BLOCKED)
            LiveScreen.CHANGED, LiveScreen.UNKNOWN -> return Decision.Denied(DenyReason.SCREEN_CHANGED)
        }
        if (!consentStillGranted()) return Decision.Denied(DenyReason.CONSENT_REVOKED)
        return Decision.Allowed
    }

    /**
     * Circle-to-Ask image upload: allowed only through the same fail-closed path. The Circle flow does not
     * yet produce a [ScreenshotRedactor.Result.Redacted] (no verified OCR engine), so it sends no image.
     */
    fun circleImageAllowed(i: Inputs, redaction: ScreenshotRedactor.Result?, liveScreen: () -> LiveScreen): Boolean =
        redaction != null && finalCheck(i, redaction, { i.consentGranted }, liveScreen) is Decision.Allowed
}
