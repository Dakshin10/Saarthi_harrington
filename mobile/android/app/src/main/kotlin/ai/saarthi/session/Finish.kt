package ai.saarthi.session

import ai.saarthi.resolve.PostSpec
import ai.saarthi.resolve.PostSpec.Want

/** Follows one phone setting through a guide: its value at the start and its value now. */
class DeviceGoalWatch(val goal: PostSpec.DeviceState) {
    private var start: Int? = null
    private var current: Int? = null

    fun observe(value: Int?) {
        if (value == null) return
        if (start == null) start = value
        current = value
    }

    /** Null when the phone could not be read. */
    val met: Boolean? get() = current?.let { holds(it, start) }

    val metAtStart: Boolean get() = start?.let { holds(it, it) } == true

    private fun holds(value: Int, before: Int?): Boolean = when (goal.want) {
        Want.ON -> value != 0
        Want.OFF -> value == 0
        Want.CHANGED -> goal.seconds?.let { value == it * MS_PER_SECOND } ?: (value != before)
    }

    private companion object {
        const val MS_PER_SECOND = 1000
    }
}

/** F9: how a guide ends. Success is said only when the phone itself shows it; otherwise ask. */
enum class Finish {
    DONE, ALREADY_DONE, ASK;

    companion object {
        /**
         * [device] is the setting the user asked for, if the phone can read it. [switchHolds] is
         * the switch seen on the last screen, and [switchHeldBefore] whether it stood that way
         * before the user touched it.
         */
        fun of(device: DeviceGoalWatch?, switchHolds: Boolean?, switchHeldBefore: Boolean): Finish = when {
            device != null -> if (device.met != true) ASK else if (device.metAtStart) ALREADY_DONE else DONE
            switchHolds == true -> if (switchHeldBefore) ALREADY_DONE else DONE
            else -> ASK
        }
    }
}
