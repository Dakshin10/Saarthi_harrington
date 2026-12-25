package ai.saarthi.action.core

/**
 * What Saarthi says during a run, one line at a time. A line is never cut off by the next one, which
 * follows as soon as it ends; of several waiting lines only the newest is still true. Taps and rings
 * never wait for it.
 */
class RunVoice(
    private val scheduler: Scheduler,
    private val isSpeaking: () -> Boolean,
    private val speak: (String) -> Unit,
) {
    private var waiting: String? = null
    private var spokenAtMs: Long? = null
    private var heard = true
    private var onlyMoment = false
    private var cancelPoll: () -> Unit = {}

    val busy: Boolean get() = waiting != null || sounding()

    fun say(line: String) {
        if (line.isBlank()) return
        if (!busy || (onlyMoment && !audible())) {
            begin(line, moment = false)
            return
        }
        val polling = waiting != null
        waiting = line
        if (!polling) poll()
    }

    /** "One moment": said only when nothing else is. */
    fun moment(line: String) {
        if (!busy) begin(line, moment = true)
    }

    /** Forgets the line that waits. */
    fun clear() {
        cancelPoll()
        waiting = null
    }

    private fun poll() {
        cancelPoll = scheduler.post(POLL_MS) {
            val line = waiting ?: return@post
            if (sounding()) {
                poll()
            } else {
                waiting = null
                begin(line, moment = false)
            }
        }
    }

    private fun begin(line: String, moment: Boolean) {
        heard = false
        onlyMoment = moment
        spokenAtMs = scheduler.nowMs()
        speak(line)
    }

    private fun audible(): Boolean = isSpeaking().also { if (it) heard = true }

    /** The voice is fetched first: a line that was just begun counts, although nothing is heard yet. */
    private fun sounding(): Boolean {
        val began = spokenAtMs ?: return isSpeaking()
        return audible() || (!heard && scheduler.nowMs() - began < START_MS)
    }

    companion object {
        const val POLL_MS = 80L
        const val START_MS = 1_500L
    }
}
