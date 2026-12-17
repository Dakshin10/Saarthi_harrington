package ai.saarthi.voice

/**
 * One request said outside the app (mid-guide "open YouTube", or a medicine red flag) that the
 * main screen picks up when it opens. Kept in memory only, read once, and dropped after
 * [MAX_AGE_MS] so an old request never starts by surprise. Never logged.
 */
object PendingAppRequest {
    const val MAX_AGE_MS = 60_000L

    private var text: String? = null
    private var atMs = 0L

    @Synchronized
    fun set(request: String, nowMs: Long = System.currentTimeMillis()) {
        text = request.trim().takeIf { it.isNotEmpty() }
        atMs = nowMs
    }

    @Synchronized
    fun take(nowMs: Long = System.currentTimeMillis()): String? {
        val out = text?.takeIf { nowMs - atMs <= MAX_AGE_MS }
        text = null
        return out
    }
}
