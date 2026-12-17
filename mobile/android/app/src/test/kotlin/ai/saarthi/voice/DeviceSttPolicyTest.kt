package ai.saarthi.voice

import ai.saarthi.voice.DeviceSttPolicy.Engine
import ai.saarthi.voice.DeviceSttPolicy.Outcome
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DeviceSttPolicyTest {

    @Test
    fun `silence ends the attempt without trying another engine`() {
        assertEquals(Outcome.NOTHING_SAID, DeviceSttPolicy.outcomeForError(DeviceSttPolicy.ERROR_NO_MATCH))
        assertEquals(Outcome.NOTHING_SAID, DeviceSttPolicy.outcomeForError(DeviceSttPolicy.ERROR_SPEECH_TIMEOUT))
    }

    @Test
    fun `missing mic permission stops every engine`() {
        assertEquals(
            Outcome.NO_PERMISSION,
            DeviceSttPolicy.outcomeForError(DeviceSttPolicy.ERROR_INSUFFICIENT_PERMISSIONS),
        )
    }

    @Test
    fun `engine problems move on to the next engine`() {
        listOf(
            DeviceSttPolicy.ERROR_NETWORK,
            DeviceSttPolicy.ERROR_NETWORK_TIMEOUT,
            DeviceSttPolicy.ERROR_SERVER,
            DeviceSttPolicy.ERROR_RECOGNIZER_BUSY,
            DeviceSttPolicy.ERROR_LANGUAGE_NOT_SUPPORTED,
            DeviceSttPolicy.ERROR_LANGUAGE_UNAVAILABLE,
            DeviceSttPolicy.ERROR_CLIENT,
            99,
        ).forEach { assertEquals("code $it", Outcome.TRY_NEXT, DeviceSttPolicy.outcomeForError(it)) }
    }

    @Test
    fun `on-device recogniser goes first only on Android 12 and later`() {
        assertEquals(listOf(Engine.ON_DEVICE, Engine.DEFAULT), DeviceSttPolicy.engines(33, true, true))
        assertEquals(listOf(Engine.DEFAULT), DeviceSttPolicy.engines(30, true, true))
        assertEquals(listOf(Engine.ON_DEVICE), DeviceSttPolicy.engines(31, true, false))
        assertTrue(DeviceSttPolicy.engines(33, false, false).isEmpty())
    }

    @Test
    fun `recorded clips need Android 13`() {
        assertTrue(DeviceSttPolicy.canRecogniseClip(33))
        assertFalse(DeviceSttPolicy.canRecogniseClip(32))
    }

    @Test
    fun `Saarthi codes map to Indian locales`() {
        assertEquals("ta-IN", DeviceSttPolicy.languageTag("ta"))
        assertEquals("ta-IN", DeviceSttPolicy.languageTag("ta_mixed"))
        assertEquals("hi-IN", DeviceSttPolicy.languageTag("HI"))
        assertEquals("kn-IN", DeviceSttPolicy.languageTag("kn"))
        assertEquals("te-IN", DeviceSttPolicy.languageTag("te"))
        assertEquals("ml-IN", DeviceSttPolicy.languageTag("ml"))
        assertEquals("en-IN", DeviceSttPolicy.languageTag("en"))
        assertEquals("en-IN", DeviceSttPolicy.languageTag("fr"))
    }

    @Test
    fun `best text skips blank hypotheses`() {
        assertEquals("Meena", DeviceSttPolicy.bestText(listOf("  ", " Meena ")))
        assertNull(DeviceSttPolicy.bestText(listOf("", " ")))
        assertNull(DeviceSttPolicy.bestText(null))
    }

    @Test
    fun `pcm drops the 44-byte wav header`() {
        val wav = ByteArray(48) { it.toByte() }
        assertArrayEquals(byteArrayOf(44, 45, 46, 47), DeviceSttPolicy.pcmOf(wav))
        assertNull(DeviceSttPolicy.pcmOf(ByteArray(44)))
    }

    @Test
    fun `level stays between 0 and 1`() {
        assertEquals(0.0, DeviceSttPolicy.levelOf(-10f), 0.0)
        assertEquals(1.0, DeviceSttPolicy.levelOf(20f), 0.0)
        assertEquals(0.5, DeviceSttPolicy.levelOf(4f), 1e-6)
    }
}
