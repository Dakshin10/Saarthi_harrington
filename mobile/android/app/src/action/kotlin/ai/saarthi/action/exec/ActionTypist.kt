package ai.saarthi.action.exec

import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.TextFields
import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.InputMethod
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.accessibility.AccessibilityNodeInfo

/**
 * Types into the focused field.
 *
 * Android 13+: commits text through the accessibility service's own input method connection
 * (needs `flagInputMethodEditor`, set only in the action flavor's a11y config). This behaves like
 * a keyboard, so apps see normal input. Older phones, or no connection: ACTION_SET_TEXT on the
 * focused node.
 *
 * A one-line field (a search box, a name) gets the new text instead of what was there; a longer
 * field (a note) keeps its text and the new text is added.
 *
 * DONE means the words were read back from the app.
 *
 * Never types into a password field, whatever the server asked. Typed text is never logged.
 */
class ActionTypist(private val service: AccessibilityService) {
    private val handler = Handler(Looper.getMainLooper())

    /** Android makes this itself before the service is connected, so it is read when needed. */
    private fun keyboard(): InputMethod? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) service.inputMethod else null

    /** Why the last text was refused: a reason code, never the text. */
    var refusal: String? = null
        private set

    private fun refuse(why: String, done: (Outcome) -> Unit) {
        refusal = why
        done(Outcome.REFUSED)
    }

    /** A text field has the focus. Without one, [type] can only use the open keyboard. */
    fun hasField(): Boolean = focusedField() != null

    fun type(text: String, done: (Outcome) -> Unit) {
        refusal = null
        val field = focusedField()
        if (field == null) {
            typeWithoutField(text, done)
            return
        }
        if (field.isPassword) {
            refuse("type_password_field", done) // passwords are the user's to type
            return
        }
        val shown = field.text?.toString().takeUnless { field.isShowingHintText }.orEmpty()
        val replace = !field.isMultiLine
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val connection = keyboardFor(field.packageName)?.currentInputConnection
            if (connection != null) {
                // Zomato's field does not report its own text; the app still answers the keyboard.
                val existing = shown.ifEmpty { textAroundCursor(connection) }
                val ok = runCatching {
                    // The tap may have put the cursor in the middle of a note.
                    if (existing.isNotEmpty()) connection.setSelection(if (replace) 0 else existing.length, existing.length)
                    connection.commitText(text, 1, null)
                }.isSuccess
                val whole = { textAroundCursor(connection) }
                val gone = if (replace) existing else ""
                if (ok) confirm(text, done, ::fieldText, whole, gone = gone) else refuse("type_commit_failed", done)
                return
            }
        }
        val args = Bundle().apply {
            putCharSequence(
                AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,
                if (replace) text else shown + text,
            )
        }
        val ok = runCatching { field.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args) }.getOrDefault(false)
        val gone = if (replace) shown else ""
        if (ok) confirm(text, done, ::fieldText, gone = gone) else refuse("type_set_text_failed", done)
    }

    private fun textAroundCursor(connection: InputMethod.AccessibilityInputConnection): String =
        runCatching { connection.getSurroundingText(MAX_TEXT, MAX_TEXT, 0)?.text?.toString() }.getOrNull().orEmpty()

    /**
     * Sending the words proves nothing: they count once the app shows them. [gone] is the old text
     * that they replace: when it is still there, a search looks for the wrong thing.
     */
    private fun confirm(
        text: String,
        done: (Outcome) -> Unit,
        vararg places: () -> String?,
        gone: String = "",
        triesLeft: Int = PROOF_TRIES,
    ) {
        handler.postDelayed({
            when {
                TextFields.anyShows(text, *places, gone = gone) -> done(Outcome.DONE)
                triesLeft == 0 -> refuse("type_not_confirmed", done)
                else -> confirm(text, done, *places, gone = gone, triesLeft = triesLeft - 1)
            }
        }, PROOF_POLL_MS)
    }

    private fun fieldText(): String? = focusedField()?.takeUnless { it.isShowingHintText }?.text?.toString()

    /**
     * Samsung Notes draws its own page: the focus stays on the page around the text, which is not a
     * field, while the keyboard is connected to it. The words are added at the cursor.
     */
    private fun typeWithoutField(text: String, done: (Outcome) -> Unit) {
        val keyboard = openKeyboard()
        if (keyboard == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            refuse(noFieldReason(), done)
            return
        }
        val ok = runCatching { keyboard.currentInputConnection?.commitText(text, 1, null) }.getOrNull() != null
        val beforeCursor = { keyboard.currentInputConnection?.getSurroundingText(text.length, 0, 0)?.text?.toString() }
        if (ok) confirm(text, done, beforeCursor) else refuse("type_commit_failed", done)
    }

    /** What stands before the cursor. Some apps tell only the keyboard, not the screen reader. */
    fun beforeCursor(length: Int): String? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return null
        return runCatching {
            openKeyboard()?.currentInputConnection?.getSurroundingText(length, 0, 0)?.text?.toString()
        }.getOrNull()
    }

    /** The keyboard's connection, when an app is waiting for plain text (never a password). */
    private fun openKeyboard(): InputMethod? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return null
        val page = runCatching { service.rootInActiveWindow?.packageName }.getOrNull()
        val keyboard = keyboardFor(page) ?: return null
        if (!keyboard.currentInputStarted || keyboard.currentInputConnection == null) return null
        return keyboard.takeIf { TextFields.keyboardTakesText(it.currentInputEditorInfo?.inputType) }
    }

    /** The keyboard, only while it is connected to [app]: it may still belong to the page before. */
    private fun keyboardFor(app: CharSequence?): InputMethod? {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU || app == null) return null
        return keyboard()?.takeIf { it.currentInputEditorInfo?.packageName == app.toString() }
    }

    private fun noFieldReason(): String {
        val focused = runCatching { service.findFocus(AccessibilityNodeInfo.FOCUS_INPUT) }.getOrNull()
        return if (focused == null) "type_no_focus" else "type_focus_not_editable"
    }

    fun sendKey(keyCode: Int, done: (Outcome) -> Unit) {
        val field = focusedField()
        if (field == null || field.isPassword) {
            done(Outcome.REFUSED)
            return
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val connection = keyboardFor(field.packageName)?.currentInputConnection
            if (connection != null) {
                val ok = runCatching {
                    connection.sendKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, keyCode))
                    connection.sendKeyEvent(KeyEvent(KeyEvent.ACTION_UP, keyCode))
                }.isSuccess
                done(if (ok) Outcome.DONE else Outcome.REFUSED)
                return
            }
        }
        done(Outcome.REFUSED) // no key path without the input method connection
    }

    private fun focusedField(): AccessibilityNodeInfo? =
        runCatching { service.findFocus(AccessibilityNodeInfo.FOCUS_INPUT) }.getOrNull()?.takeIf { it.isEditable }

    private companion object {
        const val PROOF_TRIES = 8
        const val PROOF_POLL_MS = 150L
        const val MAX_TEXT = 2_000
    }
}
