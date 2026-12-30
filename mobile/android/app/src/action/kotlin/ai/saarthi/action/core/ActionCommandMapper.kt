package ai.saarthi.action.core

import org.json.JSONObject

/**
 * Turns one server step into a concrete input on the current screen, or rejects it.
 *
 * Tree rung: the server names an element id. The phone looks the id up in the snapshot it
 * captured itself and taps that element, clear of other controls ([clearPoint]). The model never
 * supplies pixels.
 * Vision rung: a normalized point from /vision/ground is accepted only after the checks in
 * [resolveVisionPoint].
 *
 * Pure Kotlin (no Android types), so it is unit-tested directly. Rejections carry a reason code,
 * never screen text.
 */
object ActionCommandMapper {
    /** System bars and gesture zones: never tapped or swiped through. */
    const val EDGE_TOP = 0.04f
    const val EDGE_BOTTOM = 0.04f
    const val EDGE_SIDE = 0.03f
    private const val MIN_SIDE_PX = 4f

    /** A bare place: half the side of its ring, and how tall a control under it may be. */
    const val SPOT_ID = "spot"
    private const val SPOT = 0.08f
    private const val LARGEST_SPOT = 0.25f

    /** Shares of the screen width: 48 dp, and 12 dp down to none, on a phone that is 384 dp wide. */
    private const val MIN_TOUCH = 0.125f
    private val TOUCH_MARGINS = listOf(0.03f, 0.02f, 0.01f, 0f)
    private val SPOTS = listOf(0.5f, 0.35f, 0.65f, 0.2f, 0.8f, 0.1f, 0.9f)

    sealed class Target {
        data class Tap(val x: Float, val y: Float, val elementId: String?) : Target()
        data class LongPress(val x: Float, val y: Float, val elementId: String?) : Target()
        /** Focus the field at (x, y) first, then type. */
        data class TypeInto(val x: Float, val y: Float, val elementId: String, val text: String) : Target()
        data class Swipe(val x1: Float, val y1: Float, val x2: Float, val y2: Float) : Target()
        data object Back : Target()
        data object Home : Target()
        data class OpenApp(val packageName: String) : Target()
        /** Switches the phone's own torch. */
        data class Torch(val on: Boolean) : Target()
        /** Guide mode: waits until the user has switched it. */
        data class AwaitTorch(val on: Boolean) : Target()
        data class Slide(val row: ViewElement, val up: Boolean) : Target()
        /** Guide mode: waits until the user has turned it to [want]. */
        data class Wheel(val wheel: ViewElement, val want: String) : Target()
        data class OpenIntent(val spec: Map<String, Any?>) : Target()
        data class Wait(val millis: Long) : Target()
        /** Vision rung: the point is resolved later by [resolveVisionPoint]. */
        data class NeedsGrounding(val description: String) : Target()
        data class Reject(val reason: String) : Target()
    }

    fun resolve(step: ActStep, view: SnapshotView): Target {
        val w = view.screenWidth.toFloat()
        val h = view.screenHeight.toFloat()
        if (w <= 0f || h <= 0f) return Target.Reject("no_screen_size")
        return when (step.action) {
            StepAction.TAP, StepAction.LONG_PRESS -> {
                val el = tappable(step.elementId, view) ?: return Target.Reject("unknown_or_untappable_element")
                val (x, y) = clearPoint(el, view) ?: return Target.Reject("bad_bounds")
                if (step.action == StepAction.TAP) Target.Tap(x, y, el.id) else Target.LongPress(x, y, el.id)
            }
            StepAction.TYPE_TEXT -> {
                val el = view.element(step.elementId) ?: return Target.Reject("unknown_element")
                if (!el.isEditable || !el.visible) return Target.Reject("not_a_text_field")
                val text = step.text ?: return Target.Reject("no_text")
                if (text.isEmpty() || text.length > MAX_TEXT) return Target.Reject("bad_text")
                val (x, y) = centre(el, w, h) ?: return Target.Reject("bad_bounds")
                Target.TypeInto(x, y, el.id, text)
            }
            StepAction.SCROLL_DOWN -> scroll(w, h, down = true)
            StepAction.SCROLL_UP -> scroll(w, h, down = false)
            StepAction.BACK -> Target.Back
            StepAction.HOME -> Target.Home
            StepAction.OPEN_APP -> {
                val pkg = step.packageName ?: return Target.Reject("no_package")
                if (!PACKAGE.matches(pkg)) return Target.Reject("bad_package")
                if (LocalActionSafety.isDeniedPackage(pkg)) return Target.Reject("deny_package")
                Target.OpenApp(pkg)
            }
            StepAction.OPEN_INTENT -> {
                val spec = step.intent ?: return Target.Reject("no_intent")
                val map = spec.keys().asSequence().associateWith { k -> spec.opt(k).takeUnless { it == JSONObject.NULL } }
                if (map["kind"] == "SET_TORCH" || map["kind"] == "WAIT_TORCH") {
                    val on = map["on"] as? Boolean ?: return Target.Reject("torch_without_state")
                    return if (map["kind"] == "SET_TORCH") Target.Torch(on) else Target.AwaitTorch(on)
                }
                if (map["kind"] !in INTENT_KINDS) return Target.Reject("intent_not_allowed")
                Target.OpenIntent(map)
            }
            StepAction.SLIDER_UP, StepAction.SLIDER_DOWN -> {
                val row = view.element(step.elementId)?.takeIf { it.visible } ?: return Target.Reject("unknown_element")
                Target.Slide(row, up = step.action == StepAction.SLIDER_UP)
            }
            StepAction.WHEEL -> {
                val wheel = view.element(step.elementId)?.takeIf { it.visible } ?: return Target.Reject("unknown_element")
                Target.Wheel(wheel, step.text ?: return Target.Reject("no_text"))
            }
            StepAction.WAIT -> Target.Wait(WAIT_MS)
            StepAction.VISION_TAP -> {
                val desc = step.label?.takeIf { it.isNotBlank() } ?: return Target.Reject("no_target_description")
                Target.NeedsGrounding(desc)
            }
        }
    }

    /**
     * Validates a vision-rung point against the screen it was grounded on. Fails closed:
     * sensitive screen, denied app, outside the safe area, or on top of a secret field.
     */
    fun resolveVisionPoint(xNorm: Float, yNorm: Float, view: SnapshotView, longPress: Boolean = false): Target {
        if (view.sensitive) return Target.Reject("sensitive_screen")
        if (LocalActionSafety.isDeniedPackage(view.packageName)) return Target.Reject("deny_package")
        if (xNorm.isNaN() || yNorm.isNaN()) return Target.Reject("bad_point")
        if (xNorm !in EDGE_SIDE..(1f - EDGE_SIDE) || yNorm !in EDGE_TOP..(1f - EDGE_BOTTOM)) {
            return Target.Reject("point_outside_safe_area")
        }
        for (el in view.elements) {
            if (!el.visible || !contains(el.boundsNorm, xNorm, yNorm)) continue
            if (el.isEditable && LocalActionSafety.isSecretField(el.label)) return Target.Reject("secret_field")
            if (LocalActionSafety.labelBanned(el.label) != null) return Target.Reject("banned_label")
            if (LocalActionSafety.isCallLabel(el.label)) return Target.Reject("call_button")
            if (LocalActionSafety.isFinalButton(el.label, LocalActionSafety.showsPrice(view))) return Target.Reject("final_button")
            // Send, Delete and the like go through a named tap, which asks the user first.
            if (el.clickable && LocalActionSafety.labelNeedsConfirm(el.label) != null) return Target.Reject("needs_confirm")
        }
        val x = xNorm * view.screenWidth
        val y = yNorm * view.screenHeight
        return if (longPress) Target.LongPress(x, y, null) else Target.Tap(x, y, null)
    }

    /** What the ring goes around at a bare place: the smallest control there, else a spot of a finger's size. */
    fun spotAt(xNorm: Float, yNorm: Float, view: SnapshotView): ViewElement {
        val control = view.elements.filter { it.visible && it.clickable && contains(it.boundsNorm, xNorm, yNorm) }
            .minByOrNull { (it.boundsNorm[2] - it.boundsNorm[0]) * (it.boundsNorm[3] - it.boundsNorm[1]) }
            ?.takeIf { it.boundsNorm[3] - it.boundsNorm[1] <= LARGEST_SPOT }
        if (control != null) return control
        val tall = SPOT * view.screenWidth / view.screenHeight
        val around = listOf(xNorm - SPOT, yNorm - tall, xNorm + SPOT, yNorm + tall).map { it.coerceIn(0f, 1f) }
        return ViewElement(SPOT_ID, "button", null, null, clickable = true, visible = true, boundsNorm = around)
    }

    /**
     * The element itself if clickable, else its clickable ancestor, else the element when it has a
     * label: some lists (WhatsApp's contacts) react to touch without being marked clickable. An
     * unlabelled, unclickable element is never tapped, because no label rule could check it.
     */
    fun tappable(id: String?, view: SnapshotView): ViewElement? {
        val el = view.element(id) ?: return null
        if (!el.visible || !el.enabled) return null
        if (el.clickable) return el
        val anc = view.element(el.clickableAncestorId)
        if (anc != null) return anc.takeIf { it.clickable && it.visible && it.enabled }
        return el.takeIf { it.label.isNotBlank() }
    }

    fun centre(el: ViewElement, w: Float, h: Float): Pair<Float, Float>? {
        val b = el.boundsNorm
        if (b.size != 4 || b.any { it.isNaN() || it < 0f || it > 1f }) return null
        val (l, t, r, btm) = b
        if (r <= l || btm <= t) return null
        if ((r - l) * w < MIN_SIDE_PX || (btm - t) * h < MIN_SIDE_PX) return null
        val cx = (l + r) / 2f
        val cy = (t + btm) / 2f
        // A target whose centre sits in a system bar is not tapped (it would hit the bar).
        if (cy < EDGE_TOP / 2 || cy > 1f - EDGE_BOTTOM / 2) return null
        return cx * w to cy * h
    }

    /**
     * Where to press [el]: its centre, or the nearest point of it that no other control reaches. A
     * product card can have its own ADD button in the middle, and a small link can lie beside the
     * microphone: a press on the centre then does something that nobody asked for.
     * Without such a point the centre is used.
     */
    fun clearPoint(el: ViewElement, view: SnapshotView): Pair<Float, Float>? {
        val w = view.screenWidth.toFloat()
        val h = view.screenHeight.toFloat()
        val centre = centre(el, w, h) ?: return null
        val (l, t, r, b) = el.boundsNorm
        val others = view.elements.filter {
            it.clickable && it.visible && it.id != el.id && it.boundsNorm.size == 4 && !encloses(it.boundsNorm, el.boundsNorm)
        }
        val spots = listOf(centre) + SPOTS.flatMap { fx -> SPOTS.map { fy -> (l + (r - l) * fx) * w to (t + (b - t) * fy) * h } }
            .filter { (_, y) -> y >= h * EDGE_TOP / 2 && y <= h * (1f - EDGE_BOTTOM / 2) }
            .sortedBy { (x, y) -> (x - centre.first) * (x - centre.first) + (y - centre.second) * (y - centre.second) }
        // A small link may lie wholly within the widest margin: then the widest that leaves a point.
        return TOUCH_MARGINS.firstNotNullOfOrNull { margin ->
            val taken = others.map { reach(it.boundsNorm, w, h, w * margin) }
            spots.firstOrNull { (x, y) -> taken.none { contains(it, x, y) } }
        } ?: centre
    }

    /** Pixels in which a press still goes to the control (Android widens small ones to 48 dp), and [margin] around. */
    private fun reach(b: List<Float>, w: Float, h: Float, margin: Float): List<Float> {
        val half = w * MIN_TOUCH / 2f
        val cx = (b[0] + b[2]) / 2f * w
        val cy = (b[1] + b[3]) / 2f * h
        val halfW = maxOf((b[2] - b[0]) / 2f * w, half) + margin
        val halfH = maxOf((b[3] - b[1]) / 2f * h, half) + margin
        return listOf(cx - halfW, cy - halfH, cx + halfW, cy + halfH)
    }

    private fun encloses(outer: List<Float>, inner: List<Float>): Boolean =
        outer[0] <= inner[0] && outer[1] <= inner[1] && outer[2] >= inner[2] && outer[3] >= inner[3]

    /** Edge-safe scroll: a vertical swipe in the middle column, clear of system gesture zones. */
    fun scroll(w: Float, h: Float, down: Boolean): Target.Swipe {
        val x = w * 0.5f
        val low = h * 0.70f
        val high = h * 0.30f
        // "Scroll down" shows content further down: the finger moves up.
        return if (down) Target.Swipe(x, low, x, high) else Target.Swipe(x, high, x, low)
    }

    private fun contains(b: List<Float>, x: Float, y: Float): Boolean =
        b.size == 4 && x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3]

    private val PACKAGE = Regex("^[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z0-9_]+)+$")
    private val INTENT_KINDS = setOf(
        "OPEN_CALENDAR_EVENT", "SET_TIMER", "SET_ALARM", "DIAL", "SEARCH", "OPEN_SETTINGS", "SEND_TEXT", "WRITE_EMAIL",
    )
    const val MAX_TEXT = 300
    const val WAIT_MS = 1_200L
}
