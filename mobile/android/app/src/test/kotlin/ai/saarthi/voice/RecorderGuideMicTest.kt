package ai.saarthi.voice

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.CountDownLatch
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

class RecorderGuideMicTest {
    private class FakeUtterance(val wav: ByteArray?, val text: String?, val gate: CountDownLatch? = null) : Utterance {
        var cancelled = false
        var stopped = false

        override fun record(): ByteArray? {
            gate?.await(5, TimeUnit.SECONDS)
            return wav
        }

        override fun transcript() = text

        override fun requestStop() {
            stopped = true
            gate?.countDown()
        }

        override fun cancel() {
            cancelled = true
        }
    }

    private class FakeReader(val text: String?, val answers: Boolean = true) : ClipReader {
        val clips = mutableListOf<ByteArray>()
        var cancelled = 0
        private var pending: ((String?) -> Unit)? = null

        override fun read(wav: ByteArray, language: String, done: (String?) -> Unit) {
            clips += wav
            if (answers) done(text) else pending = done
            asked.countDown()
        }

        override fun cancel() {
            cancelled++
            pending?.invoke(null)
        }

        val asked = CountDownLatch(1)
    }

    private val heard = LinkedBlockingQueue<List<String?>>()
    private val wav = byteArrayOf(1, 2, 3)

    private fun listen(utterance: Utterance, reader: ClipReader?) =
        RecorderGuideMic(reader) { _, _ -> utterance }.also { mic -> mic.listen("en", 5_000) { heard += listOf(it) } }

    private fun answer() = heard.poll(5, TimeUnit.SECONDS)!!.single()

    @Test
    fun `what the server heard is used and the phone is not asked`() {
        val reader = FakeReader("wrong")
        listen(FakeUtterance(wav, "yes"), reader)
        assertEquals("yes", answer())
        assertTrue(reader.clips.isEmpty())
    }

    @Test
    fun `without an answer of the server the phone reads the same recording`() {
        val reader = FakeReader("I can't find it")
        listen(FakeUtterance(wav, null), reader)
        assertEquals("I can't find it", answer())
        assertTrue(reader.clips.single() === wav)
    }

    @Test
    fun `speech that nobody could read is blank and silence is null`() {
        listen(FakeUtterance(wav, null), FakeReader(null))
        assertEquals("", answer())
        listen(FakeUtterance(wav, null), null)
        assertEquals("", answer())
        val silent = FakeUtterance(null, "ghost")
        val reader = FakeReader("ghost")
        listen(silent, reader)
        assertNull(answer())
        assertTrue(silent.cancelled && reader.clips.isEmpty())
    }

    @Test
    fun `stop ends the recording and also the reading on the phone`() {
        val rec = FakeUtterance(null, null, CountDownLatch(1))
        listen(rec, null).stop()
        assertNull(answer())
        assertTrue(rec.stopped)

        val slow = FakeReader("late", answers = false)
        val mic = listen(FakeUtterance(wav, null), slow)
        assertTrue(slow.asked.await(5, TimeUnit.SECONDS))
        mic.stop()
        assertEquals("", answer())
        assertEquals(1, slow.cancelled)
    }
}
