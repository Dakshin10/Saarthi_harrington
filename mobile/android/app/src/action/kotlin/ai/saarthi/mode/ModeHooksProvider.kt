package ai.saarthi.mode

/** Action flavor: "Do it for me" mode (docs/ACTION_MODE_PLAN.md). Off until the user consents. */
object ModeHooksProvider {
    val instance: ModeHooks by lazy { ai.saarthi.action.ActionModeHooks() }
}
