package ai.saarthi.voice

import android.os.Handler
import android.os.Looper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** The phone's own recogniser must understand a recorded clip: it answers when the server cannot. */
@RunWith(AndroidJUnit4::class)
class DeviceSpeechRecognizerTest {
    @Test
    fun aRecordedClipBecomesWords() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val speech = instrumentation.context.assets.open("open_youtube.wav").use { it.readBytes() }
        val main = Handler(Looper.getMainLooper())
        val recognizer = DeviceSpeechRecognizer(instrumentation.targetContext, main)
        val done = CountDownLatch(1)
        var heard: DeviceSpeechRecognizer.Result? = null
        main.post {
            recognizer.recognize("en", speech, onPartial = {}, onLevel = {}) {
                heard = it
                done.countDown()
            }
        }
        assertTrue("no answer in time", done.await(55, TimeUnit.SECONDS))
        assertTrue("heard $heard", heard?.text.orEmpty().contains("youtube", ignoreCase = true))
    }
}
