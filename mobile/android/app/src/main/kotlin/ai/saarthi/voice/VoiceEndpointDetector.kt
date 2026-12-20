package ai.saarthi.voice

/**
 * Pure frame-by-frame energy endpoint detector for 16 kHz mono PCM16 utterances (20 ms frames).
 *
 * Designed to:
 * - Detect speech right away even if the user starts talking on frame 0 (no blind warmup lockout).
 * - Adapt the ambient noise floor continuously during non-speech using an asymmetric EMA so
 *   moderate background drift cannot lock the mic open until [maxClipMs].
 * - Ignore brief single-frame clicks/pops during trailing silence by requiring [RESUME_SPEECH_MS]
 *   of consecutive voiced frames before resetting the silence timer.
 * - Track peak speech energy with gentle decay so quiet trailing syllables or raised room gain
 *   still auto-stop cleanly after [endSilenceMs] of silence.
 */
class VoiceEndpointDetector(
    private val endSilenceMs: Int = END_SILENCE_MS,
    private val noSpeechTimeoutMs: Int = NO_SPEECH_TIMEOUT_MS,
    private val maxClipMs: Int = MAX_CLIP_MS,
    private val minSpeechMs: Int = MIN_SPEECH_MS,
    private val frameMs: Int = FRAME_MS,
) {
    enum class Action { CONTINUE, STOP_SPEECH_DONE, STOP_NO_SPEECH, STOP_MAX_CLIP }

    companion object {
        const val FRAME_MS = 20
        const val END_SILENCE_MS = 900
        const val NO_SPEECH_TIMEOUT_MS = 7_000
        const val MAX_CLIP_MS = 20_000
        const val MIN_SPEECH_MS = 120
        const val WARMUP_FRAMES = 4
        const val MAX_INITIAL_NOISE_RMS = 800.0
        const val IMMEDIATE_SPEECH_RMS = 2_000.0
        const val SPEECH_RMS_FLOOR = 650.0
        const val START_OVER_NOISE = 2.0
        const val END_RMS_FLOOR = 450.0
        const val END_OVER_NOISE = 1.6
        const val PEAK_SILENCE_RATIO = 0.24
        const val MAX_PEAK_SILENCE_FLOOR = 1_200.0
        const val RESUME_SPEECH_MS = 80
        const val NOISE_DOWN_ALPHA = 0.25
        const val NOISE_UP_ALPHA = 0.04
        private const val PEAK_DECAY = 0.995
    }

    var elapsedMs: Int = 0
        private set

    var speechMs: Int = 0
        private set

    var speechStarted: Boolean = false
        private set

    private var framesSeen = 0
    private var warmupMinRms = Double.MAX_VALUE
    private var noiseFloor = 0.0
    private var peakSpeechRms = 0.0
    private var silenceMs = 0
    private var speechRunMs = 0

    fun feed(rms: Double): Action {
        elapsedMs += frameMs
        framesSeen++

        if (framesSeen <= WARMUP_FRAMES) {
            if (rms < warmupMinRms) warmupMinRms = rms
            if (framesSeen == WARMUP_FRAMES) {
                noiseFloor = minOf(warmupMinRms, MAX_INITIAL_NOISE_RMS)
            }
        }

        val startThreshold = maxOf(SPEECH_RMS_FLOOR, noiseFloor * START_OVER_NOISE)
        if (!speechStarted) {
            val isImmediateSpeech = framesSeen <= WARMUP_FRAMES && rms > maxOf(IMMEDIATE_SPEECH_RMS, startThreshold)
            val isWarmSpeech = framesSeen > WARMUP_FRAMES && rms > startThreshold
            if (isImmediateSpeech || isWarmSpeech) {
                speechMs += frameMs
                speechRunMs += frameMs
                silenceMs = 0
                if (rms > peakSpeechRms) peakSpeechRms = rms
                if (speechMs >= minSpeechMs) {
                    speechStarted = true
                }
            } else {
                speechRunMs = 0
                if (framesSeen > WARMUP_FRAMES) {
                    updateNoiseFloor(rms)
                }
            }
        } else {
            val peakFloor = minOf(peakSpeechRms * PEAK_SILENCE_RATIO, MAX_PEAK_SILENCE_FLOOR)
            val endThreshold = maxOf(END_RMS_FLOOR, noiseFloor * END_OVER_NOISE, peakFloor)
            if (rms > endThreshold) {
                speechMs += frameMs
                speechRunMs += frameMs
                peakSpeechRms = maxOf(rms, peakSpeechRms * PEAK_DECAY)
                if (silenceMs == 0 || speechRunMs >= RESUME_SPEECH_MS) {
                    silenceMs = 0
                } else {
                    silenceMs += frameMs
                }
            } else {
                speechRunMs = 0
                silenceMs += frameMs
                updateNoiseFloor(rms)
            }
        }

        if (elapsedMs >= maxClipMs) return Action.STOP_MAX_CLIP
        if (!speechStarted && elapsedMs >= noSpeechTimeoutMs) return Action.STOP_NO_SPEECH
        if (speechStarted && silenceMs >= endSilenceMs) return Action.STOP_SPEECH_DONE
        return Action.CONTINUE
    }

    private fun updateNoiseFloor(rms: Double) {
        if (noiseFloor <= 0.0) {
            noiseFloor = minOf(rms, MAX_INITIAL_NOISE_RMS)
            return
        }
        val alpha = if (rms < noiseFloor) NOISE_DOWN_ALPHA else NOISE_UP_ALPHA
        noiseFloor = noiseFloor * (1.0 - alpha) + rms * alpha
    }
}
