package ai.saarthi.action

import ai.saarthi.voice.ClipReader
import ai.saarthi.voice.DeviceSpeechRecognizer
import android.content.Context
import android.os.Handler

/** Reads a recorded answer with the phone's own speech-to-text, when the server cannot. */
internal class PhoneClipReader(context: Context, private val main: Handler) : ClipReader {
    private val recognizer by lazy { DeviceSpeechRecognizer(context, main) }

    override fun read(wav: ByteArray, language: String, done: (String?) -> Unit) {
        main.post { recognizer.recognize(language, wav, onPartial = {}, onLevel = {}) { done(it.text) } }
    }

    override fun cancel() {
        main.post { recognizer.cancel() }
    }
}
