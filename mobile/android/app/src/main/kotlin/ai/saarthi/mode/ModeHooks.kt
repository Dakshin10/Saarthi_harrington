package ai.saarthi.mode

import android.accessibilityservice.AccessibilityService
import android.content.Context
import ai.saarthi.screen.RedactedSnapshot

/**
 * Extension points for an optional build flavor (docs/ACTION_MODE_PLAN.md 1.5).
 *
 * The guide flavor's [ModeHooksProvider] returns [NoModeHooks], so nothing here changes guide
 * behaviour. Only the action flavor (src/action) supplies an implementation that can act. This
 * interface names no input API: it carries no gesture, no node action and no global action.
 */
interface ModeHooks {
    /** True only in a build that ships "Do it for me" mode. */
    val actionModeAvailable: Boolean get() = false

    fun onServiceConnected(host: ModeHost) {}

    fun onServiceDestroyed() {}


    /**
     * A call from Flutter on the `ai.saarthi/host` channel that this flavor handles
     * (method names start with "action"). Returns null when the method is not handled.
     */
    fun handleBridgeCall(method: String, args: Map<String, Any?>): Any? = null

    /** The application context, given before each bridge call (consent can change before the service runs). */
    fun attachAppContext(context: Context) {}
}

/** What the accessibility service offers a flavor. Read-only screen access plus speech. */
interface ModeHost {
    val service: AccessibilityService

    /** Current spoken language code ("en", "ta", "hi", "kn", "te", "ml", "ta_mixed"). */
    val language: String

    /** Speaks in [language] (the run's own language can differ from the service's). */
    fun speak(text: String, language: String = this.language)

    /** True while something is being read out. */
    fun isSpeaking(): Boolean = false

    fun stopSpeaking() {}

    /** After a question: false while music plays, or when the user switched this off. */
    fun mayListenAfterQuestion(): Boolean = false

    /** A redacted snapshot of the current screen, built like the guide's own, or null if unreadable. */
    fun captureScreen(): CapturedScreen?

    /** Like [captureScreen] with nearly every element of a long list. Never send this one anywhere. */
    fun captureWholeScreen(): CapturedScreen? = captureScreen()

    /**
     * Finds one described control on the current app screen through the guide's own vision path
     * (on-device blurring, consent, sensitive-screen checks, then Gemini). [onPoint] gets the point as
     * a share of the screen, or null when it was not found or may not be looked for. Main thread.
     */
    fun groundOnScreen(request: GroundRequest, onPoint: (Pair<Float, Float>?) -> Unit) = onPoint(null)

    /** Reports what the user does in other apps (never in Saarthi) until called with null. Main thread. */
    fun observeUser(listener: ((UserEvent) -> Unit)?) {}

    /** Starts ordinary guide mode with the given steps JSON (the user taps every step). */
    fun startGuidedReplay(stepsJson: String, language: String, userRequest: String)
}

/** What to look for, and the backend session that asks Gemini. */
data class GroundRequest(
    val description: String,
    val goal: String,
    val language: String,
    val backendUrl: String,
    val deviceJwt: String,
    val sessionId: String,
)

/** One redacted capture. Element ids are scoped to [snapshot]'s id. */
data class CapturedScreen(
    val snapshot: RedactedSnapshot,
    val screenWidth: Int,
    val screenHeight: Int,
    val sensitive: Boolean,
    val sensitiveReason: String?,
    val capturedAtMs: Long,
)

object NoModeHooks : ModeHooks
