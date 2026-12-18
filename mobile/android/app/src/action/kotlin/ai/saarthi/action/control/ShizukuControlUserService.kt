// Adapted from freefall (MIT), Copyright (c) 2026 Ivan Malison
// https://github.com/colonelpanic8/freefall : android/.../control/ShizukuControlUserService.kt
// Trimmed for Saarthi: input commands only (no screenshots, no virtual display), org.json.
package ai.saarthi.action.control

import android.accessibilityservice.AccessibilityServiceInfo
import android.annotation.SuppressLint
import android.app.UiAutomation
import android.os.Binder
import android.os.HandlerThread
import android.os.Looper
import android.os.Process
import android.util.Log
import androidx.annotation.RequiresApi
import org.json.JSONObject
import java.lang.reflect.InvocationTargetException
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledFuture
import java.util.concurrent.TimeUnit
import kotlin.system.exitProcess

/**
 * Runs inside the Shizuku user service as shell (UID 2000). Accepts only the fixed primitives in
 * [ControlProtocol]. Logs carry the method name and the failure class only, never typed text.
 */
@RequiresApi(30)
@SuppressLint("PrivateApi", "DiscouragedPrivateApi")
class ShizukuControlUserService : IDeviceControl.Stub() {
    private class Connection(val thread: HandlerThread, val automation: UiAutomation)

    private var connection: Connection? = null
    private var pendingRelease: ScheduledFuture<*>? = null
    private val reaper = Executors.newSingleThreadScheduledExecutor { runnable ->
        Thread(runnable, "saarthi-action-control-idle").apply { isDaemon = true }
    }

    override fun destroy() {
        exitProcess(0)
    }

    @Synchronized
    override fun command(method: String, params: String, timeoutMillis: Long): String =
        try {
            val parsed = try {
                JSONObject(params)
            } catch (error: Exception) {
                throw IllegalArgumentException("Invalid command parameters", error)
            }
            var repaired = false
            withAutomation(timeoutMillis, method, onRepaired = { repaired = true }) { automation ->
                ActionPrimitives.run(automation, method, parsed)
            }
            JSONObject().put("ok", true).apply { if (repaired) put("repaired", true) }
        } catch (error: Exception) {
            Log.w(TAG, "command $method failed (${error.javaClass.simpleName})")
            ControlProtocol.encodeFailure(error)
        }.toString()

    private fun <T> withAutomation(
        timeoutMillis: Long,
        operation: String,
        onRepaired: () -> Unit,
        block: (UiAutomation) -> T,
    ): T {
        require(Process.myUid() == SHELL_UID) { "Device control must run as Android's shell user" }
        require(timeoutMillis in 1..ControlProtocol.MAX_TIMEOUT_MILLIS) { "Invalid timeout" }
        pendingRelease?.cancel(false)
        val identity = Binder.clearCallingIdentity()
        try {
            var attempt = 0
            while (true) {
                val current = connection ?: open().also { connection = it }
                try {
                    return block(current.automation).also { if (attempt > 0) onRepaired() }
                } catch (error: Exception) {
                    if (ControlProtocol.shouldReleaseAutomation(error)) release()
                    if (attempt == 0 && ControlProtocol.canRetryAfterReconnect(error)) {
                        attempt++
                        Log.w(TAG, "retrying $operation after UiAutomation reconnect")
                        continue
                    }
                    throw error
                }
            }
        } finally {
            Binder.restoreCallingIdentity(identity)
            pendingRelease = reaper.schedule({ synchronized(this) { release() } }, IDLE_MILLIS, TimeUnit.MILLISECONDS)
        }
    }

    private fun open(): Connection {
        val thread = HandlerThread("saarthi-action-control")
        thread.start()
        return try {
            Connection(thread, connect(thread.looper))
        } catch (error: Exception) {
            thread.quitSafely()
            throw error
        }
    }

    private fun release() {
        val current = connection ?: return
        connection = null
        runCatching { UiAutomation::class.java.getMethod("disconnect").invoke(current.automation) }
            .onFailure { Log.w(TAG, "UiAutomation did not disconnect") }
        current.thread.quitSafely()
    }

    private fun connect(looper: Looper): UiAutomation {
        val connectionType = Class.forName("android.app.IUiAutomationConnection")
        val uiConnection = Class.forName("android.app.UiAutomationConnection").getConstructor().newInstance()
        val automation = UiAutomation::class.java
            .getConstructor(Looper::class.java, connectionType)
            .newInstance(looper, uiConnection)
        try {
            UiAutomation::class.java
                .getMethod("connect", Int::class.javaPrimitiveType)
                .invoke(automation, FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES)
        } catch (error: InvocationTargetException) {
            throw error.targetException
        }
        automation.serviceInfo = automation.serviceInfo.apply {
            flags = flags or AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS
        }
        return automation
    }

    private companion object {
        const val TAG = "SaarthiActionControl"
        const val SHELL_UID = 2000
        const val IDLE_MILLIS = 20_000L

        // Keeps Saarthi's own accessibility service running while UiAutomation is connected.
        const val FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES = 0x1
    }
}
