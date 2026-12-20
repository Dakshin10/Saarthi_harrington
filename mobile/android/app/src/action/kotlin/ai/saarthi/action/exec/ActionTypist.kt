package ai.saarthi.action.exec

import ai.saarthi.action.core.Outcome
import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.InputMethod
import android.os.Build
import android.os.Bundle
import android.view.KeyEvent
import android.view.accessibility.AccessibilityNodeInfo
import androidx.annotation.RequiresApi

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
 * Never types into a password field, whatever the server asked. Typed text is never logged.
 */
class ActionTypist(private val service: AccessibilityService) {
    /** Set by the service's onCreateInputMethod (API 33+). */
    @Volatile
    var inputMethod: Any? = null

    @RequiresApi(Build.VERSION_CODES.TIRAMISU)
    fun createInputMethod(): InputMethod = InputMethod(service).also { inputMethod = it }

    /** A text field has the focus, so [type] has somewhere to go. */
    fun hasField(): Boolean = focusedField() != null

    fun type(text: String, done: (Outcome) -> Unit) {
        val field = focusedField()
        if (field == null) {
            done(Outcome.REFUSED)
            return
        }
        if (field.isPassword) {
            done(Outcome.REFUSED) // passwords are the user's to type
            return
        }
        val existing = field.text?.toString().takeUnless { field.isShowingHintText }.orEmpty()
        val replace = !field.isMultiLine
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val connection = (inputMethod as? InputMethod)?.currentInputConnection
            if (connection != null) {
                val ok = runCatching {
                    if (replace && existing.isNotEmpty()) connection.setSelection(0, existing.length)
                    connection.commitText(text, 1, null)
                }.isSuccess
                done(if (ok) Outcome.DONE else Outcome.REFUSED)
                return
            }
        }
        val args = Bundle().apply {
            putCharSequence(
                AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,
                if (replace) text else existing + text,
            )
        }
        val ok = runCatching { field.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args) }.getOrDefault(false)
        done(if (ok) Outcome.DONE else Outcome.REFUSED)
    }

    fun sendKey(keyCode: Int, done: (Outcome) -> Unit) {
        val field = focusedField()
        if (field == null || field.isPassword) {
            done(Outcome.REFUSED)
            return
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val connection = (inputMethod as? InputMethod)?.currentInputConnection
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
}
