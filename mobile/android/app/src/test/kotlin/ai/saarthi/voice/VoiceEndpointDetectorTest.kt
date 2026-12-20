package ai.saarthi.voice

import ai.saarthi.voice.VoiceEndpointDetector.Action
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class VoiceEndpointDetectorTest {

    private fun feedFrames(detector: VoiceEndpointDetector, count: Int, rms: Double): Action {
        var last = Action.CONTINUE
        repeat(count) {
            last = detector.feed(rms)
            if (last != Action.CONTINUE) return last
        }
        return last
    }

    @Test
    fun normalSpeechInQuietRoom_autoStopsAfterSilence() {
        val d = VoiceEndpointDetector()
        // 200 ms ambient silence, 600 ms speech, then trailing silence.
        assertEquals(Action.CONTINUE, feedFrames(d, 10, 150.0))
        assertEquals(Action.CONTINUE, feedFrames(d, 30, 2_800.0))
        assertTrue(d.speechStarted)
        // 880 ms silence -> still waiting; 900 ms (45 frames) -> stops.
        assertEquals(Action.CONTINUE, feedFrames(d, 44, 150.0))
        assertEquals(Action.STOP_SPEECH_DONE, d.feed(150.0))
    }

    @Test
    fun immediateSpeechFromFrameZero_loudAndModerate_detectedAndAutoStops() {
        for (speechRms in listOf(3_500.0, 2_050.0)) {
            val d = VoiceEndpointDetector()
            assertEquals(Action.CONTINUE, feedFrames(d, 20, speechRms))
            assertTrue("Expected speechStarted for rms=$speechRms", d.speechStarted)
            val action = feedFrames(d, 50, 120.0)
            assertEquals(Action.STOP_SPEECH_DONE, action)
        }
    }

    @Test
    fun shortSingleWordName_triggersSpeechStartedAndAutoStops() {
        val d = VoiceEndpointDetector()
        // 100 ms silence, then 140 ms (7 frames) short name ("Om" / "Raj"), then silence.
        assertEquals(Action.CONTINUE, feedFrames(d, 5, 180.0))
        assertEquals(Action.CONTINUE, feedFrames(d, 7, 2_400.0))
        assertTrue(d.speechStarted)
        val action = feedFrames(d, 50, 180.0)
        assertEquals(Action.STOP_SPEECH_DONE, action)
        assertTrue(d.elapsedMs < VoiceEndpointDetector.NO_SPEECH_TIMEOUT_MS)
    }

    @Test
    fun briefClicksDuringTrailingSilence_doNotResetSilenceTimer() {
        val d = VoiceEndpointDetector()
        assertEquals(Action.CONTINUE, feedFrames(d, 5, 150.0))
        assertEquals(Action.CONTINUE, feedFrames(d, 20, 3_000.0))
        assertTrue(d.speechStarted)

        // 20 frames (400 ms) silence, 2 frames (40 ms) click (< 80 ms RESUME_SPEECH_MS), then 23 frames silence -> 45 * 20 = 900 ms.
        assertEquals(Action.CONTINUE, feedFrames(d, 20, 150.0))
        assertEquals(Action.CONTINUE, feedFrames(d, 2, 2_500.0))
        assertEquals(Action.CONTINUE, feedFrames(d, 22, 150.0))
        assertEquals(Action.STOP_SPEECH_DONE, d.feed(150.0))
    }

    @Test
    fun multiWordNameWithMidPause_resetsSilenceAndStopsAfterSecondWord() {
        val d = VoiceEndpointDetector()
        assertEquals(Action.CONTINUE, feedFrames(d, 5, 150.0))
        // First word (300 ms)
        assertEquals(Action.CONTINUE, feedFrames(d, 15, 2_600.0))
        // 400 ms mid-pause
        assertEquals(Action.CONTINUE, feedFrames(d, 20, 150.0))
        // Second word (200 ms, >= 80 ms RESUME_SPEECH_MS)
        assertEquals(Action.CONTINUE, feedFrames(d, 10, 2_600.0))
        // Trailing silence: must require a full 900 ms after the second word.
        assertEquals(Action.CONTINUE, feedFrames(d, 44, 150.0))
        assertEquals(Action.STOP_SPEECH_DONE, d.feed(150.0))
    }

    @Test
    fun ambientNoiseRisingAfterLoudSpeech_stillAutoStopsBeforeMaxClip() {
        val d = VoiceEndpointDetector()
        assertEquals(Action.CONTINUE, feedFrames(d, 5, 200.0))
        assertEquals(Action.CONTINUE, feedFrames(d, 30, 4_000.0))
        assertTrue(d.speechStarted)
        // Room noise drifts up to 900 RMS (higher than old static 900 floor, below peak * 0.24 = 960).
        val action = feedFrames(d, 60, 900.0)
        assertEquals(Action.STOP_SPEECH_DONE, action)
        assertTrue(d.elapsedMs < VoiceEndpointDetector.MAX_CLIP_MS)
    }

    @Test
    fun steadyLoudAmbientNoise_doesNotFalseTriggerAndHitsNoSpeechTimeout() {
        val d = VoiceEndpointDetector()
        val totalFrames = VoiceEndpointDetector.NO_SPEECH_TIMEOUT_MS / VoiceEndpointDetector.FRAME_MS
        val action = feedFrames(d, totalFrames, 1_200.0)
        assertFalse(d.speechStarted)
        assertEquals(Action.STOP_NO_SPEECH, action)
    }
}
