package ai.saarthi.action.exec

import ai.saarthi.action.core.ActionExecutor
import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.LocalActionSafety
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.control.ControlProtocol
import ai.saarthi.action.control.ShizukuControlHost
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import org.json.JSONObject
import java.util.concurrent.Executors

/**
 * Optional executor: input injected by the Shizuku shell helper (works where accessibility
 * gestures are blocked by an app). Same contract as [AccessibilityActionExecutor]: turns, Stop
 * refuses late results, password fields refused (in the helper), denied apps not controlled.
 */
class ShizukuActionExecutor(
    private val host: ShizukuControlHost,
    private val size: () -> Pair<Int, Int>,
    private val foregroundPackage: () -> String?,
    private val phoneLocked: () -> Boolean,
) : ActionExecutor {
    private val worker = Executors.newSingleThreadExecutor { r -> Thread(r, "saarthi-shizuku-exec").apply { isDaemon = true } }
    private val main = Handler(Looper.getMainLooper())

    @Volatile
    private var turn = 0

    override val screenWidth: Int get() = size().first
    override val screenHeight: Int get() = size().second

    override fun userMustAnswer(): Boolean =
        !phoneLocked() && foregroundPackage() in LocalActionSafety.SYSTEM_PROMPT_PACKAGES

    override fun canControl(): Boolean {
        if (phoneLocked()) return false
        if (host.availability() != ShizukuControlHost.Availability.READY) return false
        return !LocalActionSafety.isDeniedPackage(foregroundPackage())
    }

    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) =
        send(ControlProtocol.TAP, JSONObject().put("x", x.toInt()).put("y", y.toInt()), done)

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) =
        send(ControlProtocol.LONG_PRESS, JSONObject().put("x", x.toInt()).put("y", y.toInt()), done)

    override fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, done: (Outcome) -> Unit) = send(
        ControlProtocol.SWIPE,
        JSONObject().put("startX", x1.toInt()).put("startY", y1.toInt()).put("endX", x2.toInt())
            .put("endY", y2.toInt()).put("duration", SWIPE_MS),
        done,
    )

    override fun typeText(text: String, done: (Outcome) -> Unit) =
        send(ControlProtocol.INPUT, JSONObject().put("text", text), done)

    override fun key(key: ActionKey, done: (Outcome) -> Unit) {
        when (key) {
            ActionKey.BACK -> globalBack(done)
            ActionKey.HOME -> globalHome(done)
            ActionKey.ENTER -> send(ControlProtocol.KEY, JSONObject().put("key_code", KeyEvent.KEYCODE_ENTER), done)
            ActionKey.TAB -> send(ControlProtocol.KEY, JSONObject().put("key_code", KeyEvent.KEYCODE_TAB), done)
            ActionKey.DELETE -> send(ControlProtocol.KEY, JSONObject().put("key_code", KeyEvent.KEYCODE_DEL), done)
        }
    }

    override fun globalBack(done: (Outcome) -> Unit) = send(ControlProtocol.GLOBAL, JSONObject().put("action", 1), done)

    override fun globalHome(done: (Outcome) -> Unit) = send(ControlProtocol.GLOBAL, JSONObject().put("action", 2), done)

    override fun releaseAll() {
        turn++
    }

    private fun send(method: String, params: JSONObject, done: (Outcome) -> Unit) {
        if (ControlProtocol.validate(method, params) != null) {
            main.post { done(Outcome.INVALID) }
            return
        }
        val myTurn = turn
        worker.execute {
            // Queued work from before Stop never reaches the screen.
            val outcome = if (myTurn != turn) {
                Outcome.REFUSED
            } else {
                ControlProtocol.outcomeOf(host.command(method, params, TIMEOUT_MS))
            }
            main.post { done(if (myTurn == turn) outcome else Outcome.REFUSED) }
        }
    }

    private companion object {
        const val SWIPE_MS = 320L
        const val TIMEOUT_MS = 5_000L
    }
}
