package ai.saarthi.action

import ai.saarthi.action.control.ShizukuControlHost
import ai.saarthi.action.core.LocalDecisionLink
import ai.saarthi.action.exec.AccessibilityActionExecutor
import ai.saarthi.action.exec.ActionTypist
import ai.saarthi.action.widget.SaarthiWidget
import ai.saarthi.action.widget.WidgetKind
import ai.saarthi.mode.ModeHooks
import ai.saarthi.mode.ModeHost
import ai.saarthi.voice.WidgetTap
import android.content.Context

/**
 * Action flavor entry point, reached from the accessibility service and the Flutter bridge.
 *
 * Bridge methods (channel `ai.saarthi/host`):
 * - `actionModeStatus` → {available, consent, running, shizuku}
 * - `actionSetConsent` {granted} → revoking stops any run and clears action state
 * - `actionSetMode` {mode} → Boolean: "guide" or "action", also shown on the home screen widget
 * - `actionSetOldGuide` {old} → Boolean: guide with the old engine, or on this loop (default)
 * - `actionSetGuideUserOpensApps` {on} → Boolean: in Guide the user opens the app, or Saarthi does
 * - `actionStart` {goal, language, backendUrl, deviceJwt, visionConsent, mode?} → Boolean; mode "guide" needs no consent
 * - `actionKnows` {goal, language} → Boolean: the phone has its own way to do this, without a server
 * - `actionStop`, `actionSteer` {text}, `actionTeachBack`
 * - `actionRedrawWidgets`: the app's language changed
 * - `actionPinWidget` {kind} → Boolean: asks the home screen to add that widget
 * - `actionWidgetPreviews` → {kind: PNG bytes}
 */
class ActionModeHooks : ModeHooks {
    override val actionModeAvailable: Boolean get() = true

    private var host: ModeHost? = null
    private var appContext: Context? = null
    private var controller: ActionSessionController? = null

    override fun attachAppContext(context: Context) {
        appContext = context
    }

    override fun onServiceConnected(host: ModeHost) {
        this.host = host
        if (appContext == null) appContext = host.service.applicationContext
        controller = ActionSessionController(host, AccessibilityActionExecutor(host.service, ActionTypist(host.service)))
    }

    override fun onServiceDestroyed() {
        controller?.stop()
        controller = null
        host = null
    }

    override fun handleBridgeCall(method: String, args: Map<String, Any?>): Any? {
        val ctx = appContext ?: host?.service
        return when (method) {
            "actionModeStatus" -> mapOf(
                "available" to true,
                "serviceConnected" to (host != null),
                "consent" to (ctx?.let { ActionConsent.granted(it) } ?: false),
                "mode" to (if (ctx != null && AssistModeStore.isAction(ctx)) WidgetTap.ACTION else WidgetTap.GUIDE),
                "guideLoop" to (ctx?.let { GuideEngine.usesActionLoop(it) } ?: false),
                "guideUserOpensApps" to (ctx?.let { GuideEngine.userOpensApps(it) } ?: false),
                "running" to (controller?.running ?: false),
                "shizuku" to (ctx?.let { ShizukuControlHost(it).availability().name } ?: "UNKNOWN"),
            )
            "actionSetConsent" -> {
                val c = ctx ?: return false
                val granted = args["granted"] == true
                if (!granted) controller?.stop()
                ActionConsent.set(c, granted)
                SaarthiWidget.redrawAll(c)
                true
            }
            "actionSetMode" -> {
                val c = ctx ?: return false
                val saved = AssistModeStore.set(c, args["mode"] == WidgetTap.ACTION)
                SaarthiWidget.redrawAll(c)
                saved
            }
            "actionSetOldGuide" -> {
                val c = ctx ?: return false
                controller?.stop()
                GuideEngine.useOld(c, args["old"] == true)
                true
            }
            "actionSetGuideUserOpensApps" -> {
                val c = ctx ?: return false
                controller?.stop()
                GuideEngine.letUserOpenApps(c, args["on"] == true)
                true
            }
            "actionStart" -> controller?.start(args) ?: false
            "actionKnows" -> LocalDecisionLink.knows(args["goal"] as? String ?: "")
            "actionAgain" -> controller?.startAgain(args) ?: false
            "actionStop" -> {
                controller?.stop(silent = args["silent"] == true)
                true
            }
            "actionSteer" -> {
                (args["text"] as? String)?.let { controller?.steer(it) }
                true
            }
            "actionRedrawWidgets" -> {
                val c = ctx ?: return false
                SaarthiWidget.redrawAll(c)
                true
            }
            "actionPinWidget" -> {
                val c = ctx ?: return false
                WidgetKind.of(args["kind"] as? String)?.pin(c) ?: false
            }
            "actionWidgetPreviews" -> ctx?.let { WidgetKind.pictures(it) }.orEmpty()
            "actionTeachBack" -> {
                controller?.teachBack()
                true
            }
            else -> null
        }
    }
}
