package ai.saarthi.voice

/**
 * Rules for the Android speech recogniser, used when Saarthi's own speech-to-text (the backend:
 * streaming, then clip upload) cannot answer. Pure Kotlin so it is unit-tested on the JVM.
 */
object DeviceSttPolicy {

    /** Which Android recogniser to try. */
    enum class Engine { ON_DEVICE, DEFAULT }

    /** How one recogniser attempt ended. */
    enum class Outcome {
        /** Words were recognised. */
        TEXT,

        /** The person said nothing (or nothing recognisable): stop, do not try another engine. */
        NOTHING_SAID,

        /** This engine cannot do it (language missing, busy, network, unsupported): try the next. */
        TRY_NEXT,

        /** Mic permission is missing: no engine can help. */
        NO_PERMISSION,
    }

    // android.speech.SpeechRecognizer error codes (copied so this file has no Android imports).
    const val ERROR_NETWORK_TIMEOUT = 1
    const val ERROR_NETWORK = 2
    const val ERROR_AUDIO = 3
    const val ERROR_SERVER = 4
    const val ERROR_CLIENT = 5
    const val ERROR_SPEECH_TIMEOUT = 6
    const val ERROR_NO_MATCH = 7
    const val ERROR_RECOGNIZER_BUSY = 8
    const val ERROR_INSUFFICIENT_PERMISSIONS = 9
    const val ERROR_TOO_MANY_REQUESTS = 10
    const val ERROR_SERVER_DISCONNECTED = 11
    const val ERROR_LANGUAGE_NOT_SUPPORTED = 12
    const val ERROR_LANGUAGE_UNAVAILABLE = 13
    const val ERROR_CANNOT_CHECK_SUPPORT = 14
    const val ERROR_CANNOT_LISTEN_TO_DOWNLOAD_EVENTS = 15

    fun outcomeForError(code: Int): Outcome = when (code) {
        ERROR_NO_MATCH, ERROR_SPEECH_TIMEOUT -> Outcome.NOTHING_SAID
        ERROR_INSUFFICIENT_PERMISSIONS -> Outcome.NO_PERMISSION
        else -> Outcome.TRY_NEXT
    }

    /**
     * Engines to try, in order. The on-device recogniser (Android 12+, no network) comes first when
     * the phone has one; the default recognition service (usually Google, may use the network) next.
     */
    fun engines(sdk: Int, onDeviceAvailable: Boolean, defaultAvailable: Boolean): List<Engine> = buildList {
        if (sdk >= 31 && onDeviceAvailable) add(Engine.ON_DEVICE)
        if (defaultAvailable) add(Engine.DEFAULT)
    }

    /** Recognising an already recorded clip needs EXTRA_AUDIO_SOURCE (Android 13+). */
    fun canRecogniseClip(sdk: Int): Boolean = sdk >= 33

    /** BCP-47 tag for the Saarthi language code; unknown codes use Indian English. */
    fun languageTag(code: String): String = when (code.lowercase().substringBefore('_')) {
        "ta" -> "ta-IN"
        "hi" -> "hi-IN"
        "kn" -> "kn-IN"
        "te" -> "te-IN"
        "ml" -> "ml-IN"
        else -> "en-IN"
    }

    /** The best result: the first non-blank hypothesis, trimmed. Null when there is none. */
    fun bestText(results: List<String>?): String? = results?.firstOrNull { it.isNotBlank() }?.trim()

    /** PCM samples of a 16-bit WAV clip from VoiceClipRecorder: everything after the 44-byte header. */
    fun pcmOf(wav: ByteArray): ByteArray? = if (wav.size > WAV_HEADER) wav.copyOfRange(WAV_HEADER, wav.size) else null

    const val WAV_HEADER = 44

    /** SpeechRecognizer RMS (about -2..10 dB) scaled to the 0..1 level Flutter's mic ring uses. */
    fun levelOf(rmsDb: Float): Double = ((rmsDb + 2f) / 12f).coerceIn(0f, 1f).toDouble()
}
