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

/** [GuideMic] on the phone's microphone, with streaming speech-to-text. */
class RecorderGuideMic : GuideMic {
    @Volatile
    private var recorder: VoiceClipRecorder? = null

    override fun listen(language: String, noSpeechTimeoutMs: Long, done: (String?) -> Unit) {
        val streamer = StreamingTranscriber.open(language, onPartial = {})
        val rec = VoiceClipRecorder(onPcm = { streamer?.send(it) }, noSpeechTimeoutMs = noSpeechTimeoutMs.toInt())
        recorder = rec
        Thread {
            val wav = runCatching { rec.recordUtterance() }.getOrNull()
            val text = if (wav == null) {
                streamer?.cancel()
                null
            } else {
                streamer?.finish()?.text.orEmpty()
            }
            if (recorder === rec) recorder = null
            done(text)
        }.apply { name = "saarthi-guide-talk" }.start()
    }

    override fun stop() {
        recorder?.requestStop()
    }
}
