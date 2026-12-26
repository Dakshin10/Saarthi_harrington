package ai.saarthi.action

import android.content.Context
import androidx.core.content.edit

/** Where a choice is kept; the phone's preferences, or a map in tests. */
interface ModePrefs {
    var actionChosen: Boolean
    val consent: Boolean
}

/** Guide or Action, shared by the app and the widget. Without the user's consent it is always Guide. */
class AssistModeChoice(private val prefs: ModePrefs) {
    val mayUseAction: Boolean get() = prefs.consent
    val isAction: Boolean get() = prefs.consent && prefs.actionChosen

    /** False when Action was asked for without consent: the choice stays Guide. */
    fun choose(action: Boolean): Boolean {
        if (action && !prefs.consent) return false
        prefs.actionChosen = action
        return true
    }
}

object AssistModeStore {
    /** The same file as [ActionConsent], which clears it when consent is withdrawn. */
    private const val PREFS = "saarthi_action_mode"
    private const val KEY = "action_chosen"

    private fun choice(context: Context) = AssistModeChoice(object : ModePrefs {
        private val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        override var actionChosen: Boolean
            get() = prefs.getBoolean(KEY, false)
            set(value) = prefs.edit { putBoolean(KEY, value) }
        override val consent: Boolean get() = ActionConsent.granted(context)
    })

    fun isAction(context: Context): Boolean = choice(context).isAction

    fun mayUseAction(context: Context): Boolean = choice(context).mayUseAction

    fun set(context: Context, action: Boolean): Boolean = choice(context).choose(action)
}
