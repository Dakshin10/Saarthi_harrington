package ai.saarthi.overlay

/**
 * The ways the guide's bar can be drawn again without a new step: the mic opening or closing, the
 * card growing or shrinking, a drag, the Move button. They hold the last step they drew.
 */
internal class PanelRedraws {
    var controls: (() -> Unit)? = null
    var step: (() -> Unit)? = null
    var layout: (() -> Unit)? = null
    var move: (() -> Unit)? = null

    /** Forgets that step, so nothing can put the bar back after the guide ended or was stopped. */
    fun onPanelRemoved() {
        controls = null
        step = null
        layout = null
        move = null
    }
}
