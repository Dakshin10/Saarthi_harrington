// Adapted from freefall (MIT), Copyright (c) 2026 Ivan Malison
// https://github.com/colonelpanic8/freefall : android/.../control/ShizukuPrimitives.kt
// Trimmed for Saarthi: no pinch, BACK/HOME globals only, three keys, password fields refused.
package ai.saarthi.action.control

import android.app.UiAutomation
import android.os.Bundle
import android.os.SystemClock
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.accessibility.AccessibilityNodeInfo
import androidx.annotation.RequiresApi
import org.json.JSONObject

/** Fixed touch, key, text and navigation primitives injected via UiAutomation in the Shizuku helper. */
@RequiresApi(30)
internal object ActionPrimitives {
    interface InputInjector {
        fun injectMotion(event: MotionEvent): Boolean

        fun injectKey(event: KeyEvent): Boolean

        fun performGlobal(action: Int): Boolean

        fun setFocusedText(text: String): Boolean
    }

    private class UiAutomationInjector(private val automation: UiAutomation) : InputInjector {
        override fun injectMotion(event: MotionEvent): Boolean = automation.injectInputEvent(event, true)

        override fun injectKey(event: KeyEvent): Boolean = automation.injectInputEvent(event, true)

        override fun performGlobal(action: Int): Boolean = automation.performGlobalAction(action)

        override fun setFocusedText(text: String): Boolean {
            val root = automation.rootInActiveWindow
                ?: throw ControlProtocol.Failure("no active window", dispatched = false, recoverable = true)
            val field = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)?.takeIf { it.isEditable }
                ?: throw ControlProtocol.Failure("no text field is focused", dispatched = false, recoverable = false)
            if (field.isPassword) {
                throw ControlProtocol.Failure("password fields are typed by the user", dispatched = false, recoverable = false)
            }
            val existing = field.text?.toString().takeUnless { field.isShowingHintText }.orEmpty()
            val args = Bundle().apply {
                putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, existing + text)
            }
            return field.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
        }
    }

    fun run(automation: UiAutomation, method: String, params: JSONObject) = run(UiAutomationInjector(automation), method, params)

    fun run(injector: InputInjector, method: String, params: JSONObject) {
        ControlProtocol.validate(method, params)?.let { throw IllegalArgumentException(it) }
        when (method) {
            ControlProtocol.TAP -> {
                val x = params.getInt("x")
                val y = params.getInt("y")
                gesture(injector, x, y, x, y, ControlProtocol.TAP_MILLIS)
            }
            ControlProtocol.LONG_PRESS -> {
                val x = params.getInt("x")
                val y = params.getInt("y")
                gesture(injector, x, y, x, y, ControlProtocol.LONG_PRESS_MILLIS)
            }
            ControlProtocol.SWIPE -> gesture(
                injector,
                params.getInt("startX"),
                params.getInt("startY"),
                params.getInt("endX"),
                params.getInt("endY"),
                params.getLong("duration"),
            )
            ControlProtocol.GLOBAL -> {
                if (!injector.performGlobal(params.getInt("action"))) {
                    throw ControlProtocol.Failure("the system refused the action", dispatched = false, recoverable = true)
                }
            }
            ControlProtocol.KEY -> {
                val code = params.getInt("key_code")
                val now = SystemClock.uptimeMillis()
                key(injector, KeyEvent(now, now, KeyEvent.ACTION_DOWN, code, 0), dispatched = false)
                key(injector, KeyEvent(now, SystemClock.uptimeMillis(), KeyEvent.ACTION_UP, code, 0), dispatched = true)
            }
            ControlProtocol.INPUT -> {
                if (!injector.setFocusedText(params.getString("text"))) {
                    throw ControlProtocol.Failure("the field did not accept the text", dispatched = false, recoverable = false)
                }
            }
        }
    }

    private fun gesture(injector: InputInjector, startX: Int, startY: Int, endX: Int, endY: Int, durationMillis: Long) {
        val downTime = SystemClock.uptimeMillis()
        if (!inject(injector, motion(downTime, downTime, MotionEvent.ACTION_DOWN, startX.toFloat(), startY.toFloat()))) {
            throw ControlProtocol.Failure("touch was not accepted", dispatched = false, recoverable = true)
        }
        var x = startX.toFloat()
        var y = startY.toFloat()
        try {
            val path = ControlProtocol.strokePath(startX, startY, endX, endY, durationMillis)
            for ((index, point) in path.withIndex()) {
                val (offset, px, py) = point
                SystemClock.sleep((downTime + offset - SystemClock.uptimeMillis()).coerceAtLeast(0))
                x = px
                y = py
                if (index < path.lastIndex && (startX != endX || startY != endY)) {
                    check(inject(injector, motion(downTime, SystemClock.uptimeMillis(), MotionEvent.ACTION_MOVE, x, y)))
                }
            }
            check(inject(injector, motion(downTime, SystemClock.uptimeMillis(), MotionEvent.ACTION_UP, x, y)))
        } catch (_: Exception) {
            // The finger must never stay down: cancel whatever was started.
            inject(injector, motion(downTime, SystemClock.uptimeMillis(), MotionEvent.ACTION_CANCEL, x, y))
            throw ControlProtocol.Failure("the gesture was only partly delivered", dispatched = true, recoverable = true)
        }
    }

    private fun motion(downTime: Long, eventTime: Long, action: Int, x: Float, y: Float) =
        MotionEvent.obtain(downTime, eventTime, action, x, y, 0).apply { source = InputDevice.SOURCE_TOUCHSCREEN }

    private fun inject(injector: InputInjector, event: MotionEvent): Boolean =
        try {
            injector.injectMotion(event)
        } finally {
            event.recycle()
        }

    private fun key(injector: InputInjector, event: KeyEvent, dispatched: Boolean) {
        val sourced = KeyEvent.changeFlags(event, event.flags).apply { source = InputDevice.SOURCE_KEYBOARD }
        if (!injector.injectKey(sourced)) {
            val detail = if (dispatched) "the key was only partly delivered" else "the key was not accepted"
            throw ControlProtocol.Failure(detail, dispatched = dispatched, recoverable = true)
        }
    }
}
