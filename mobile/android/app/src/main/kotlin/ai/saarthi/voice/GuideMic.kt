package ai.saarthi.voice

/** Records one utterance for the mid-guide conversation. */
interface GuideMic {
    /**
     * Opens the mic once. [done] gets null when nothing was said, a blank text when the speech
     * could not be read, and may arrive on any thread.
     */
    fun listen(language: String, noSpeechTimeoutMs: Long, done: (String?) -> Unit)

    fun stop()
}

/** Turns a clip that was already recorded into text without the server. */
interface ClipReader {
    /** [done] gets null when the clip could not be read. */
    fun read(wav: ByteArray, language: String, done: (String?) -> Unit)

    fun cancel()
}

/** One recording that is read by the server while it is made. */
interface Utterance {
    /** The recording, or null when nothing was said. Blocks until the user stops speaking. */
    fun record(): ByteArray?

    /** What the server heard, or null when it could not say. */
    fun transcript(): String?

    fun requestStop()

    fun cancel()
}

private class StreamedUtterance(language: String, noSpeechMs: Int) : Utterance {
    private val streamer = StreamingTranscriber.open(language, onPartial = {})
    private val recorder = VoiceClipRecorder(onPcm = { streamer?.send(it) }, noSpeechTimeoutMs = noSpeechMs)

    override fun record() = recorder.recordUtterance()

    override fun transcript() = streamer?.finish()?.text

    override fun requestStop() = recorder.requestStop()

    override fun cancel() {
        streamer?.cancel()
    }
}

/**
 * [GuideMic] on the phone's microphone, with streaming speech-to-text. When the server gives no
 * text, [fallback] reads the same recording, so the user does not have to say it again.
 */
class RecorderGuideMic(
    private val fallback: ClipReader? = null,
    private val open: (language: String, noSpeechMs: Int) -> Utterance = ::StreamedUtterance,
) : GuideMic {
    @Volatile
    private var current: Utterance? = null

    @Volatile
    private var reading = false

    override fun listen(language: String, noSpeechTimeoutMs: Long, done: (String?) -> Unit) {
        val rec = open(language, noSpeechTimeoutMs.toInt())
        current = rec
        Thread {
            val wav = runCatching { rec.record() }.getOrNull()
            val heard = if (wav == null) null else rec.transcript()
            if (wav == null) rec.cancel()
            val latest = current === rec
            if (latest) current = null
            when {
                wav == null -> done(null)
                heard == null && fallback != null && latest -> {
                    reading = true
                    fallback.read(wav, language) {
                        reading = false
                        done(it.orEmpty())
                    }
                }
                else -> done(heard.orEmpty())
            }
        }.apply { name = "saarthi-guide-talk" }.start()
    }

    override fun stop() {
        current?.requestStop()
        if (reading) fallback?.cancel()
    }
}
