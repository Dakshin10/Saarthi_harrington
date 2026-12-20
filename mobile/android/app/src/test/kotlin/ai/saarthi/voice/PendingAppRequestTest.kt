package ai.saarthi.voice

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PendingAppRequestTest {
    @Test
    fun `a request is read once`() {
        PendingAppRequest.set("open YouTube", nowMs = 1_000L)
        assertEquals("open YouTube", PendingAppRequest.take(nowMs = 2_000L))
        assertNull(PendingAppRequest.take(nowMs = 2_000L))
    }

    @Test
    fun `an old request is dropped`() {
        PendingAppRequest.set("call my son", nowMs = 0L)
        assertNull(PendingAppRequest.take(nowMs = PendingAppRequest.MAX_AGE_MS + 1))
    }

    @Test
    fun `blank requests are ignored`() {
        PendingAppRequest.set("   ", nowMs = 0L)
        assertNull(PendingAppRequest.take(nowMs = 1L))
    }
}
