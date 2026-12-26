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

/**
 * [GuideMic] on the phone's microphone, with streaming speech-to-text. When the server gives no
 * text, [fallback] reads the same recording, so the user does not have to say it again.
 */
class RecorderGuideMic(private val fallback: ClipReader? = null) : GuideMic {
    @Volatile
    private var recorder: VoiceClipRecorder? = null

    @Volatile
    private var reading = false

    override fun listen(language: String, noSpeechTimeoutMs: Long, done: (String?) -> Unit) {
        val streamer = StreamingTranscriber.open(language, onPartial = {})
        val rec = VoiceClipRecorder(onPcm = { streamer?.send(it) }, noSpeechTimeoutMs = noSpeechTimeoutMs.toInt())
        recorder = rec
        Thread {
            val wav = runCatching { rec.recordUtterance() }.getOrNull()
            val heard = if (wav == null) {
                streamer?.cancel()
                null
            } else {
                streamer?.finish()?.text
            }
            val current = recorder === rec
            if (current) recorder = null
            when {
                wav == null -> done(null)
                heard == null && fallback != null && current -> {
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
        recorder?.requestStop()
        if (reading) fallback?.cancel()
    }
}
