package ai.saarthi.voice

import android.content.Context
import android.content.Intent
import android.media.AudioFormat
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.ParcelFileDescriptor
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.util.Log
import ai.saarthi.voice.DeviceSttPolicy.Engine
import ai.saarthi.voice.DeviceSttPolicy.Outcome

/**
 * Android's own speech-to-text, Saarthi's fallback when its backend speech-to-text cannot answer
 * (offline, no session, server error). Tries the on-device recogniser first (Android 12+), then the
 * phone's default recognition service.
 *
 * Two modes:
 * - live: opens the mic and listens to one utterance (the person speaks again);
 * - clip (Android 13+): recognises a clip Saarthi already recorded, so nobody has to repeat it.
 *
 * Everything runs on the main thread, as SpeechRecognizer requires.
 */
class DeviceSpeechRecognizer(private val context: Context, private val main: Handler) {

    /** [text] when words were heard. [error]: null (nothing said), or why no engine could answer. */
    data class Result(val text: String?, val error: String? = null)

    companion object {
        private const val TAG = "DeviceStt"
        private const val ATTEMPT_TIMEOUT_MS = 25_000L
        const val ERR_UNAVAILABLE = "unavailable"
        const val ERR_NO_PERMISSION = "no_permission"
        const val ERR_CLIP_UNSUPPORTED = "clip_unsupported"
    }

    private var recognizer: SpeechRecognizer? = null
    private var pipeRead: ParcelFileDescriptor? = null
    private var attempt = 0
    private var finish: ((Result) -> Unit)? = null

    /**
     * Recognises one utterance in [language] (Saarthi code, e.g. "ta"). [clip] is a 16 kHz mono
     * 16-bit WAV from VoiceClipRecorder, or null to listen live. [done] is called exactly once.
     */
    fun recognize(
        language: String,
        clip: ByteArray?,
        onPartial: (String) -> Unit,
        onLevel: (Double) -> Unit,
        done: (Result) -> Unit,
    ) {
        cancel()
        if (clip != null && !DeviceSttPolicy.canRecogniseClip(Build.VERSION.SDK_INT)) {
            done(Result(null, ERR_CLIP_UNSUPPORTED))
            return
        }
        val onDevice = Build.VERSION.SDK_INT >= 31 &&
            runCatching { SpeechRecognizer.isOnDeviceRecognitionAvailable(context) }.getOrDefault(false)
        val default = runCatching { SpeechRecognizer.isRecognitionAvailable(context) }.getOrDefault(false)
        val engines = DeviceSttPolicy.engines(Build.VERSION.SDK_INT, onDevice, default)
        Log.i(TAG, "recognize lang=$language clip=${clip?.size} engines=$engines")
        if (engines.isEmpty()) {
            done(Result(null, ERR_UNAVAILABLE))
            return
        }
        finish = done
        runEngine(engines, 0, DeviceSttPolicy.languageTag(language), clip, onPartial, onLevel)
    }

    /** Stops any recognition in progress; the pending callback gets "nothing said". */
    fun cancel() {
        val pending = finish
        cleanUp()
        pending?.invoke(Result(null))
    }

    private fun runEngine(
        engines: List<Engine>,
        index: Int,
        tag: String,
        clip: ByteArray?,
        onPartial: (String) -> Unit,
        onLevel: (Double) -> Unit,
    ) {
        if (index >= engines.size) {
            // Every engine rejected EXTRA_AUDIO_SOURCE clip playback: let Flutter try live mic once.
            complete(Result(null, if (clip != null) ERR_CLIP_UNSUPPORTED else ERR_UNAVAILABLE))
            return
        }
        cleanUpEngine()
        val token = ++attempt
        val engine = engines[index]
        var lastPartial: String? = null
        val rec = runCatching {
            if (engine == Engine.ON_DEVICE && Build.VERSION.SDK_INT >= 31) {
                SpeechRecognizer.createOnDeviceSpeechRecognizer(context)
            } else {
                SpeechRecognizer.createSpeechRecognizer(context)
            }
        }.getOrNull()
        if (rec == null) {
            Log.i(TAG, "engine $engine could not be created")
            runEngine(engines, index + 1, tag, clip, onPartial, onLevel)
            return
        }
        recognizer = rec
        val next = { runEngine(engines, index + 1, tag, clip, onPartial, onLevel) }

        rec.setRecognitionListener(object : RecognitionListener {
            override fun onResults(results: Bundle?) {
                if (token != attempt) return
                val text = DeviceSttPolicy.bestText(results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION))
                    ?: lastPartial
                Log.i(TAG, "engine $engine onResults hasText=${text != null}")
                if (text != null) {
                    complete(Result(text))
                } else if (clip != null && index + 1 < engines.size) {
                    // Clip already passed speech-energy detection; give the default engine a try.
                    next()
                } else {
                    complete(Result(null))
                }
            }

            override fun onError(error: Int) {
                if (token != attempt) return
                Log.i(TAG, "engine $engine error $error hasPartial=${lastPartial != null}")
                val partial = lastPartial
                if (partial != null) {
                    // Keep words already recognised before pipe EOF / recognizer timeout.
                    complete(Result(partial))
                    return
                }
                when (DeviceSttPolicy.outcomeForError(error)) {
                    Outcome.NOTHING_SAID -> {
                        if (clip != null && index + 1 < engines.size) next()
                        else complete(Result(null))
                    }
                    Outcome.NO_PERMISSION -> complete(Result(null, ERR_NO_PERMISSION))
                    else -> next()
                }
            }

            override fun onPartialResults(partialResults: Bundle?) {
                if (token != attempt) return
                DeviceSttPolicy.bestText(partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION))
                    ?.let {
                        lastPartial = it
                        onPartial(it)
                    }
            }

            override fun onRmsChanged(rmsdB: Float) {
                if (token == attempt && clip == null) onLevel(DeviceSttPolicy.levelOf(rmsdB))
            }

            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onEvent(eventType: Int, params: Bundle?) {}
        })

        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, tag)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, tag)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            if (engine == Engine.ON_DEVICE) putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
        }
        if (clip != null && !attachClip(intent, clip)) {
            next()
            return
        }
        val started = runCatching { rec.startListening(intent) }.isSuccess
        if (!started) {
            next()
            return
        }
        main.postDelayed({
            if (token == attempt) {
                Log.i(TAG, "engine $engine timed out")
                next()
            }
        }, ATTEMPT_TIMEOUT_MS)
    }

    /** Feeds the recorded PCM through a pipe (EXTRA_AUDIO_SOURCE, Android 13+). */
    private fun attachClip(intent: Intent, clip: ByteArray): Boolean {
        if (Build.VERSION.SDK_INT < 33) return false
        val pcm = DeviceSttPolicy.pcmOf(clip) ?: return false
        val pipe = runCatching { ParcelFileDescriptor.createPipe() }.getOrNull() ?: return false
        pipeRead = pipe[0]
        intent.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE, pipe[0])
        intent.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_CHANNEL_COUNT, 1)
        intent.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_ENCODING, AudioFormat.ENCODING_PCM_16BIT)
        intent.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_SAMPLING_RATE, VoiceClipRecorder.SAMPLE_RATE)
        Thread {
            runCatching {
                ParcelFileDescriptor.AutoCloseOutputStream(pipe[1]).use { out ->
                    var offset = 0
                    val chunkBytes = 3_200 // 100 ms of 16 kHz mono PCM16
                    while (offset < pcm.size) {
                        val len = minOf(chunkBytes, pcm.size - offset)
                        out.write(pcm, offset, len)
                        offset += len
                    }
                    // Trailing silence so the recognizer's VAD endpoints cleanly before EOF.
                    out.write(ByteArray(VoiceClipRecorder.SAMPLE_RATE * 2 * 4 / 10))
                    out.flush()
                }
            }
        }.apply { name = "saarthi-device-stt-clip" }.start()
        return true
    }

    private fun complete(result: Result) {
        val done = finish
        cleanUp()
        done?.invoke(result)
    }

    private fun cleanUp() {
        finish = null
        cleanUpEngine()
    }

    private fun cleanUpEngine() {
        attempt++
        recognizer?.let { r ->
            runCatching { r.cancel() }
            runCatching { r.destroy() }
        }
        recognizer = null
        pipeRead?.let { runCatching { it.close() } }
        pipeRead = null
    }
}
