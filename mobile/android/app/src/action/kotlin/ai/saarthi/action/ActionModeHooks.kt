package ai.saarthi.action

import ai.saarthi.mode.ModeHooks

/** Action flavor entry point. Phase 1 placeholder: available, but no run can start yet. */
class ActionModeHooks : ModeHooks {
    override val actionModeAvailable: Boolean get() = true
}
