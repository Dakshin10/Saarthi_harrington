// Adapted from freefall (MIT), Copyright (c) 2026 Ivan Malison
// https://github.com/colonelpanic8/freefall : android/.../control/ShizukuControlHost.kt
// Rewritten small and callback-free for Saarthi: availability, bind on demand, one blocking call.
package ai.saarthi.action.control

import android.content.ComponentName
import android.content.Context
import android.content.ServiceConnection
import android.content.pm.PackageManager
import android.os.Build
import android.os.IBinder
import android.os.RemoteException
import org.json.JSONObject
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Talks to [ShizukuControlUserService] through Shizuku. Optional: the accessibility executor is
 * the default, and this is only used when the user has Shizuku running and has granted it.
 */
class ShizukuControlHost(private val context: Context) {
    enum class Availability { NOT_INSTALLED, NOT_RUNNING, TOO_OLD, NO_PERMISSION, READY }

    private val args by lazy {
        rikka.shizuku.Shizuku.UserServiceArgs(ComponentName(context.packageName, ShizukuControlUserService::class.java.name))
            .daemon(false)
            .processNameSuffix("action_control")
            .tag("saarthi-action-control")
            .version(1)
    }

    @Volatile
    private var service: IDeviceControl? = null

    @Volatile
    private var connected = CountDownLatch(1)

    private val connection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName?, binder: IBinder?) {
            service = binder?.takeIf { it.pingBinder() }?.let { IDeviceControl.Stub.asInterface(it) }
            connected.countDown()
        }

        override fun onServiceDisconnected(name: ComponentName?) {
            service = null
            connected = CountDownLatch(1)
        }
    }

    fun availability(): Availability {
        if (Build.VERSION.SDK_INT < 30) return Availability.TOO_OLD // UiAutomation injection needs Android 11
        val installed = runCatching { context.packageManager.getApplicationInfo(SHIZUKU_PACKAGE, 0) }.isSuccess
        if (!installed) return Availability.NOT_INSTALLED
        if (!runCatching { rikka.shizuku.Shizuku.pingBinder() }.getOrDefault(false)) return Availability.NOT_RUNNING
        if (runCatching { rikka.shizuku.Shizuku.isPreV11() }.getOrDefault(true)) return Availability.TOO_OLD
        val granted = runCatching { rikka.shizuku.Shizuku.checkSelfPermission() }.getOrNull() == PackageManager.PERMISSION_GRANTED
        return if (granted) Availability.READY else Availability.NO_PERMISSION
    }

    fun requestPermission(requestCode: Int) {
        runCatching { rikka.shizuku.Shizuku.requestPermission(requestCode) }
    }

    /**
     * One primitive. Blocking: call off the main thread. Null when the helper cannot be reached
     * or the call broke mid-way (the caller treats null as UNKNOWN).
     */
    fun command(method: String, params: JSONObject, timeoutMillis: Long): JSONObject? {
        val svc = ensureBound(BIND_TIMEOUT_MS) ?: return null
        return try {
            JSONObject(svc.command(method, params.toString(), timeoutMillis))
        } catch (_: RemoteException) {
            service = null
            null
        } catch (_: RuntimeException) {
            null
        }
    }

    fun unbind() {
        runCatching { rikka.shizuku.Shizuku.unbindUserService(args, connection, true) }
        service = null
    }

    private fun ensureBound(timeoutMs: Long): IDeviceControl? {
        service?.takeIf { it.asBinder().isBinderAlive }?.let { return it }
        if (availability() != Availability.READY) return null
        connected = CountDownLatch(1)
        runCatching { rikka.shizuku.Shizuku.bindUserService(args, connection) }.onFailure { return null }
        connected.await(timeoutMs, TimeUnit.MILLISECONDS)
        return service
    }

    companion object {
        const val SHIZUKU_PACKAGE = "moe.shizuku.privileged.api"
        private const val BIND_TIMEOUT_MS = 4_000L
    }
}
