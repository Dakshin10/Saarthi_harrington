package ai.saarthi.action

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.IOException
import java.io.InterruptedIOException
import java.net.SocketTimeoutException
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.TimeUnit

/**
 * HTTP link to the backend's action endpoint (`POST /v1/sessions/{id}/action`).
 *
 * Each run gets its own backend session, so its message sequence numbers never collide with the
 * guide conversation's. Messages are sent in order on one worker thread; every reply message is
 * handed to [onMessage] (on the worker thread: the caller posts it to the main thread).
 * When the connection breaks, or cannot be made, the same message is sent again a few times, with
 * longer and longer pauses: the server knows it by its content and gives the same answer. After a
 * slow answer it is not repeated; the user has waited long enough. [onRestored] is told before a
 * reply that needed this, because the screen may have changed meanwhile.
 * Nothing here logs request or reply bodies.
 */
class ActionBackendLink(
    baseUrl: String,
    private val deviceJwt: String,
    private val onMessage: (JSONObject) -> Unit,
    private val onFailure: (String) -> Unit,
    private val againAfterMs: Long = 1_000,
    private val onRestored: () -> Unit = {},
) {
    private val base = baseUrl.trimEnd('/')
    private val worker = Executors.newSingleThreadExecutor { r -> Thread(r, "saarthi-action-link").apply { isDaemon = true } }
    private val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(25, TimeUnit.SECONDS)
        .callTimeout(30, TimeUnit.SECONDS)
        .retryOnConnectionFailure(false) // counted here, not twice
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
        if (sessionId == null) onFailure("no_session")
    }

    fun send(message: JSONObject) = inOrder {
        if (closed) return@inOrder
        val sid = sessionId ?: return@inOrder
        val reply = post("$base/v1/sessions/$sid/action", message)
        if (reply == null) {
            onFailure("network")
            return@inOrder
        }
        val messages = reply.optJSONArray("messages") ?: return@inOrder
        if (neededRetry && !closed) onRestored()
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

    fun close() {
        closed = true
        worker.shutdown()
    }

    /** Did the last [post] get its answer only after a broken connection? Used on the worker only. */
    private var neededRetry = false

    private fun post(url: String, body: JSONObject): JSONObject? {
        neededRetry = false
        val startedNs = System.nanoTime()
        for (pause in PAUSES + 0L) {
            try {
                return call(url, body)
            } catch (e: IOException) {
                val waitedMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNs)
                if (pause == 0L || closed || !isBroken(e) || waitedMs > LONGEST_TRY_MS) return null
            } catch (_: Exception) {
                return null // an answer that is not JSON
            }
            neededRetry = true
            Thread.sleep(pause * againAfterMs)
            if (closed) return null
        }
        return null
    }

    /** A connection that broke or was never made. An answer that takes too long is something else. */
    private fun isBroken(e: IOException): Boolean =
        e !is InterruptedIOException || (e is SocketTimeoutException && "connect" in e.message.orEmpty())

    private fun call(url: String, body: JSONObject): JSONObject? {
        val request = Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $deviceJwt")
            .post(body.toString().toRequestBody(JSON))
            .build()
        return http.newCall(request).execute().use { resp ->
            if (!resp.isSuccessful) return@use null
            resp.body?.string()?.let(::JSONObject)
        }
    }

    private companion object {
        /** Pauses before the second, third and fourth try, in units of [againAfterMs]. */
        val PAUSES = listOf(1L, 3L, 6L)
        const val LONGEST_TRY_MS = 15_000L // the run gives up on the server after 30 s
        val JSON = "application/json; charset=utf-8".toMediaType()
    }
}
