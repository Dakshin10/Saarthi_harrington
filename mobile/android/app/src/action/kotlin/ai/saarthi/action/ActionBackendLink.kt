package ai.saarthi.action

import okhttp3.ConnectionPool
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.TimeUnit

/**
 * HTTP link to the backend's action endpoint (`POST /v1/sessions/{id}/action`).
 *
 * Each run gets its own backend session, so its message sequence numbers never collide with the
 * guide conversation's. Messages are sent in order on one worker thread; every reply message is
 * handed to [onMessage] (on the worker thread: the caller posts it to the main thread).
 * A broken link ends the run. An old command cannot resume after reconnection.
 * Nothing here logs request or reply bodies.
 */
class ActionBackendLink(
    baseUrl: String,
    private val deviceJwt: String,
    private val onMessage: (JSONObject) -> Unit,
    private val onFailure: (String) -> Unit,
) {
    private val base = baseUrl.trimEnd('/')
    private val worker = Executors.newSingleThreadExecutor { r -> Thread(r, "saarthi-action-link").apply { isDaemon = true } }
    private val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(25, TimeUnit.SECONDS)
        .callTimeout(30, TimeUnit.SECONDS)
        // Guide can be idle for minutes. Never reuse a socket closed by the server or USB bridge.
        .connectionPool(ConnectionPool(0, 1, TimeUnit.SECONDS))
        .retryOnConnectionFailure(false)
        .build()

    /** The run's backend session, once it is open. */
    @Volatile
    var sessionId: String? = null
        private set

    @Volatile
    private var closed = false

    /** Opens the run's backend session. If it fails, [onFailure] is told and later sends do nothing. */
    fun open(uiLocale: String) = inOrder {
        val body = JSONObject().put("entry_point", "action").put("ui_locale", uiLocale)
        val reply = post("$base/v1/sessions", body)
        sessionId = reply?.optString("session_id")?.takeIf { it.startsWith("sess_") }
        if (!closed && sessionId == null) onFailure(if (reply == null) failure else "no_session")
    }

    fun send(message: JSONObject) {
        // Stop is local and preempts even the first request, before a run ID exists.
        if (message.optString("command") == "STOP") {
            close()
            return
        }
        inOrder { deliver(message) }
    }

    /** Why the last call gave nothing: "network", or "http_" and the status the server answered with. */
    private var failure = NO_ANSWER

    private fun deliver(message: JSONObject) {
        if (closed) return
        val sid = sessionId ?: return
        val reply = post("$base/v1/sessions/$sid/action", message)
        if (reply == null) {
            if (!closed) {
                close()
                onFailure(failure)
            }
            return
        }
        val messages = reply.optJSONArray("messages") ?: return
        for (i in 0 until messages.length()) {
            messages.optJSONObject(i)?.let { if (!closed) onMessage(it) }
        }
    }

    /** Runs [block] on the worker, after everything sent before it. Does nothing once closed. */
    private fun inOrder(block: () -> Unit) {
        if (closed) return
        try {
            worker.execute(block)
        } catch (_: RejectedExecutionException) {
            // Closed between the check and the call: the run is over.
        }
    }

    private var activeCall: okhttp3.Call? = null

    @Synchronized
    fun close() {
        closed = true
        activeCall?.cancel()
        http.dispatcher.cancelAll()
        worker.shutdownNow()
    }

    private fun post(url: String, body: JSONObject): JSONObject? {
        failure = NO_ANSWER
        return try {
            call(url, body)
        } catch (_: IOException) {
            null
        } catch (_: org.json.JSONException) {
            failure = "bad_reply"
            null
        }
    }

    private fun call(url: String, body: JSONObject): JSONObject? {
        val request = Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $deviceJwt")
            .post(body.toString().toRequestBody(JSON))
            .build()
        val call = http.newCall(request)
        synchronized(this) {
            if (closed) return null
            activeCall = call
        }
        return try {
            call.execute().use { resp ->
                if (!resp.isSuccessful) {
                    failure = "http_${resp.code}"
                    return@use null
                }
                resp.body?.string()?.let(::JSONObject)
            }
        } finally {
            synchronized(this) { activeCall = null }
        }
    }

    private companion object {
        const val NO_ANSWER = "network"
        val JSON = "application/json; charset=utf-8".toMediaType()
    }
}
