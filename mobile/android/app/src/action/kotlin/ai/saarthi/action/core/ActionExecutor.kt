package ai.saarthi.action.core

/**
 * Result of one input primitive.
 *
 * DONE: the input reached the screen. REFUSED: the executor declined (Stop pressed, protected
 * screen, locked phone, password field, the system cancelled the gesture). INVALID: the request
 * itself was malformed. UNKNOWN: the input may or may not have happened (the result was lost);
 * the run must stop and ask the user to look at the screen.
 */
enum class Outcome { DONE, REFUSED, INVALID, UNKNOWN }

/** Named keys the agent may press. Anything else is rejected before it reaches an executor. */
enum class ActionKey { ENTER, BACK, HOME, TAB, DELETE }

/**
 * The phone's hands. Coordinates are physical screen pixels. Every call answers exactly once
 * through [done]; implementations never throw to the caller.
 *
 * Implementations: AccessibilityActionExecutor (default, dispatchGesture), ShizukuActionExecutor
 * (optional, shell-user input injection) and FakeActionExecutor (tests).
 */
interface ActionExecutor {
    /** Screen size in pixels, for clamping and for mapping normalized bounds. */
    val screenWidth: Int
    val screenHeight: Int

    /** False on a locked phone or on screens Saarthi must never touch (itself, permissions, installer). */
    fun canControl(): Boolean

    /** Android itself asks something in front of the app ("Allow location?"). Only the user answers it. */
    fun userMustAnswer(): Boolean = false

    /** The user opened Saarthi itself, for example to ask for something else. */
    fun userIsInSaarthi(): Boolean = false

    /** Something of the system (a notification that has just come) lies over this point, in pixels. */
    fun coveredAt(x: Float, y: Float): Boolean = false

    fun tap(x: Float, y: Float, done: (Outcome) -> Unit)

    fun longPress(x: Float, y: Float, done: (Outcome) -> Unit)

    fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, done: (Outcome) -> Unit)

    /** Types into the focused field. Refuses password fields. */
    fun typeText(text: String, done: (Outcome) -> Unit)

    /**
     * Moves the slider inside [slider]'s row one step, through accessibility, never by a swipe. DONE
     * only when the slider's own value changed the asked way. Refused by hands that cannot see it.
     */
    fun slide(slider: ViewElement, up: Boolean, done: (Outcome) -> Unit) = done(Outcome.REFUSED)

    /** Where the slider inside [slider]'s row stands, 0 to 1. Null when it cannot be read. */
    fun sliderValue(slider: ViewElement): Float? = null

    /** The last [length] letters before the cursor, as the app tells the keyboard. Never a password. */
    fun textBeforeCursor(length: Int): String? = null

    /** False only when the page is known to have nothing more that way. */
    fun canScroll(down: Boolean): Boolean = true

    /** True when a list on the page says that there is more below. Told to the server. */
    fun hasMoreBelow(): Boolean = false

    /** Waits until the user switched the torch. Only guide mode does; it switches nothing itself. */
    fun awaitTorch(on: Boolean, done: (Outcome) -> Unit) = done(Outcome.REFUSED)

    /** Waits until the user turned this wheel to [want]. Only guide mode does. */
    fun awaitWheel(wheel: ViewElement, want: String, done: (Outcome) -> Unit) = done(Outcome.REFUSED)

    fun key(key: ActionKey, done: (Outcome) -> Unit)

    fun globalBack(done: (Outcome) -> Unit)

    fun globalHome(done: (Outcome) -> Unit)

    /** Leaves Saarthi's own screen when a run starts there. */
    fun leaveSaarthi(done: (Outcome) -> Unit) = globalHome(done)

    /** Told before each step what it is about. Only guide mode needs more than the point. */
    fun aim(aim: Aim) = Unit

    /** Why the last input was not DONE, when there is more to say than the [Outcome]. */
    val reason: String? get() = null

    /**
     * Stop: invalidate every queued input (late gestures are refused) and lift anything held.
     * Safe to call at any time, from any state.
     */
    fun releaseAll()
}
