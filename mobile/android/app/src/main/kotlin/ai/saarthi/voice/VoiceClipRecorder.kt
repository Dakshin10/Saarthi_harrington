package ai.saarthi.voice

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.AudioEffect
import android.media.audiofx.NoiseSuppressor
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.sqrt

/**
 * Records one spoken utterance as a 16 kHz mono PCM16 WAV clip with adaptive energy-based endpointing
 * via [VoiceEndpointDetector]: stops after [endSilenceMs] of silence once speech started, after
 * [noSpeechTimeoutMs] without speech (returns null; default [NO_SPEECH_TIMEOUT_MS], shorter for an
 * answer window), at [maxClipMs], or when [requestStop] is called.
 * Each 20 ms frame also goes to [onPcm] as it is recorded (streaming speech-to-text).
 * The phone's noise suppressor and echo canceller are used where available,
 * so Saarthi's own voice and background noise are not heard as the user.
 * Blocking: call from a background thread.
 */
class VoiceClipRecorder(
    private val onLevel: (Float) -> Unit = {},
    private val onPcm: (ByteArray) -> Unit = {},
    private val noSpeechTimeoutMs: Int = NO_SPEECH_TIMEOUT_MS,
    private val endSilenceMs: Int = VoiceEndpointDetector.END_SILENCE_MS,
    private val maxClipMs: Int = VoiceEndpointDetector.MAX_CLIP_MS,
) {
    companion object {
        const val SAMPLE_RATE = 16_000
        private const val FRAME_SAMPLES = 320 // 20 ms
        const val NO_SPEECH_TIMEOUT_MS = VoiceEndpointDetector.NO_SPEECH_TIMEOUT_MS
        private const val MANUAL_STOP_MIN_SPEECH_MS = 60
        private const val LEVEL_FULL_SCALE = 6000.0
    }

    @Volatile
    private var stopRequested = false

    fun requestStop() {
        stopRequested = true
    }

    /** Returns a WAV clip, or null when no speech was heard or the mic is unavailable. */
    @SuppressLint("MissingPermission")
    fun recordUtterance(): ByteArray? {
        stopRequested = false
        val minBuf = AudioRecord.getMinBufferSize(
            SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
        )
        if (minBuf <= 0) return null
        val record = runCatching {
            AudioRecord(
                MediaRecorder.AudioSource.VOICE_RECOGNITION,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                maxOf(minBuf, FRAME_SAMPLES * 2 * 8),
            )
        }.getOrNull() ?: return null
        if (record.state != AudioRecord.STATE_INITIALIZED) {
            record.release()
            return null
        }
        val effects = attachVoiceEffects(record.audioSessionId)
        val pcm = ByteArrayOutputStream()
        val frame = ShortArray(FRAME_SAMPLES)
        val detector = VoiceEndpointDetector(
            endSilenceMs = endSilenceMs,
            noSpeechTimeoutMs = noSpeechTimeoutMs,
            maxClipMs = maxClipMs,
        )
        ListeningState.active = true
        try {
            record.startRecording()
            while (!stopRequested) {
                val n = record.read(frame, 0, FRAME_SAMPLES)
                if (n <= 0) break
                val rms = rms(frame, n)
                onLevel((rms / LEVEL_FULL_SCALE).coerceIn(0.0, 1.0).toFloat())
                val bytes = frameBytes(frame, n)
                pcm.write(bytes)
                onPcm(bytes)
                val action = detector.feed(rms)
                if (action != VoiceEndpointDetector.Action.CONTINUE) break
            }
        } finally {
            runCatching { record.stop() }
            effects.forEach { runCatching { it.release() } }
            record.release()
            ListeningState.active = false
            onLevel(0f)
        }
        // A manual stop after some speech still counts as an utterance.
        val manualWithSpeech = stopRequested && detector.speechMs >= MANUAL_STOP_MIN_SPEECH_MS
        if (!detector.speechStarted && !manualWithSpeech) return null
        return wrapWav(pcm.toByteArray())
    }

    private fun rms(frame: ShortArray, n: Int): Double {
        var sum = 0.0
        for (i in 0 until n) sum += frame[i].toDouble() * frame[i]
        return sqrt(sum / n)
    }

    private fun frameBytes(frame: ShortArray, n: Int): ByteArray {
        val bb = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN)
        for (i in 0 until n) bb.putShort(frame[i])
        return bb.array()
    }

    private fun attachVoiceEffects(sessionId: Int): List<AudioEffect> {
        val effects = mutableListOf<AudioEffect>()
        if (NoiseSuppressor.isAvailable()) runCatching { NoiseSuppressor.create(sessionId) }.getOrNull()?.let(effects::add)
        if (AcousticEchoCanceler.isAvailable()) {
            runCatching { AcousticEchoCanceler.create(sessionId) }.getOrNull()?.let(effects::add)
        }
        effects.forEach { runCatching { it.enabled = true } }
        return effects
    }

    private fun wrapWav(pcm: ByteArray): ByteArray {
        val header = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN)
        header.put("RIFF".toByteArray())
        header.putInt(36 + pcm.size)
        header.put("WAVE".toByteArray())
        header.put("fmt ".toByteArray())
        header.putInt(16)
        header.putShort(1) // PCM
        header.putShort(1) // mono
        header.putInt(SAMPLE_RATE)
        header.putInt(SAMPLE_RATE * 2)
        header.putShort(2)
        header.putShort(16)
        header.put("data".toByteArray())
        header.putInt(pcm.size)
        return header.array() + pcm
    }
}
