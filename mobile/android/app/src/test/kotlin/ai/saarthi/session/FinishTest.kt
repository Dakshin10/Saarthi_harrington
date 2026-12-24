package ai.saarthi.session

import ai.saarthi.resolve.PostSpec
import ai.saarthi.resolve.PostSpec.Device
import ai.saarthi.resolve.PostSpec.Want
import org.junit.Assert.assertEquals
import org.junit.Test

/** F9: what a guide may say when it ends. */
class FinishTest {

    private fun watch(device: Device, want: Want, vararg seen: Int?, seconds: Int? = null) =
        DeviceGoalWatch(PostSpec.DeviceState(device, want, seconds)).also { w -> seen.forEach(w::observe) }

    @Test fun `on and off follow the phone`() {
        assertEquals(true, watch(Device.WIFI, Want.ON, 0, 1).met)
        assertEquals("Wi-Fi kept on in aeroplane mode is on", true, watch(Device.WIFI, Want.ON, 2).met)
        assertEquals(false, watch(Device.BLUETOOTH, Want.ON, 0).met)
        assertEquals(true, watch(Device.TORCH, Want.OFF, 1, 0).met)
        assertEquals("never read", null, watch(Device.TORCH, Want.ON).met)
    }

    @Test fun `a changed timeout means a different value than at the start`() {
        assertEquals(false, watch(Device.SCREEN_TIMEOUT, Want.CHANGED, 600_000, 600_000).met)
        assertEquals(true, watch(Device.SCREEN_TIMEOUT, Want.CHANGED, 600_000, 120_000).met)
        assertEquals("a named value must be that value", false, watch(Device.SCREEN_TIMEOUT, Want.CHANGED, 600_000, 30_000, seconds = 120).met)
        assertEquals(true, watch(Device.SCREEN_TIMEOUT, Want.CHANGED, 600_000, 120_000, seconds = 120).met)
    }

    @Test fun `already done only when it was true at the start`() {
        assertEquals(Finish.ALREADY_DONE, Finish.of(watch(Device.WIFI, Want.ON, 1), false, false))
        assertEquals(Finish.DONE, Finish.of(watch(Device.WIFI, Want.ON, 0, 1), false, false))
        assertEquals(Finish.ALREADY_DONE, Finish.of(watch(Device.SCREEN_TIMEOUT, Want.CHANGED, 120_000, seconds = 120), false, false))
    }

    @Test fun `without proof the user is asked`() {
        assertEquals("the phone says Wi-Fi is still off", Finish.ASK, Finish.of(watch(Device.WIFI, Want.ON, 0, 0), true, false))
        assertEquals("the phone state could not be read", Finish.ASK, Finish.of(watch(Device.TORCH, Want.ON), true, false))
        assertEquals("nothing on this phone can prove it", Finish.ASK, Finish.of(null, null, false))
        assertEquals(Finish.ASK, Finish.of(null, false, true))
    }

    @Test fun `a switch seen in the asked position is proof`() {
        assertEquals(Finish.DONE, Finish.of(null, true, false))
        assertEquals(Finish.ALREADY_DONE, Finish.of(null, true, true))
    }
}
