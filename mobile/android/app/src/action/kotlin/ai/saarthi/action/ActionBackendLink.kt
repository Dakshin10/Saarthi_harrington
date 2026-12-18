package ai.saarthi.action

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * HTTP link to the backend's action endpoint (`POST /v1/sessions/{id}/action`).
 *
 * Each run gets its own backend session, so its message sequence numbers never collide with the
 * guide conversation's. Messages are sent in order on one worker thread; every reply message is
 * handed to [onMessage] (on the worker thread: the caller posts it to the main thread).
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
        .build()

    @Volatile
    private var sessionId: String? = null

    @Volatile
    private var closed = false

    /** Opens the run's backend session; [done] gets true when ready. */
    fun open(uiLocale: String, done: (Boolean) -> Unit) {
        worker.execute {
            val body = JSONObject().put("entry_point", "action").put("ui_locale", uiLocale)
            val reply = post("$base/v1/sessions", body)
            sessionId = reply?.optString("session_id")?.takeIf { it.startsWith("sess_") }
            done(sessionId != null)
        }
    }

    fun send(message: JSONObject) {
        worker.execute {
            if (closed) return@execute
            val sid = sessionId ?: return@execute onFailure("no_session")
            val reply = post("$base/v1/sessions/$sid/action", message)
            if (reply == null) {
                onFailure("network")
                return@execute
            }
            val messages = reply.optJSONArray("messages") ?: return@execute
            for (i in 0 until messages.length()) {
                messages.optJSONObject(i)?.let { if (!closed) onMessage(it) }
            }
        }
    }

    fun close() {
        closed = true
        worker.shutdown()
    }

    private fun post(url: String, body: JSONObject): JSONObject? = runCatching {
        val request = Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $deviceJwt")
            .post(body.toString().toRequestBody(JSON))
            .build()
        http.newCall(request).execute().use { resp ->
            if (!resp.isSuccessful) return@use null
            resp.body?.string()?.let(::JSONObject)
        }
    }.getOrNull()

    private companion object {
        val JSON = "application/json; charset=utf-8".toMediaType()
    }
}
