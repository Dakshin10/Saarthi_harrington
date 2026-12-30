package ai.saarthi.action.core

import org.json.JSONArray
import org.json.JSONObject

/** One element of a redacted snapshot, as the phone sent it to the backend. */
data class ViewElement(
    val id: String,
    val role: String,
    val text: String?,
    val desc: String?,
    val clickable: Boolean,
    val visible: Boolean,
    /** [left, top, right, bottom] in 0..1 of the physical screen. */
    val boundsNorm: List<Float>,
    val clickableAncestorId: String? = null,
    val scrollable: Boolean = false,
    /** Switch / checkbox state, when the element has one (the recipe rung reads it). */
    val checked: Boolean? = null,
    /** Inside a list that scrolls. A button outside it stays where it is. */
    val inList: Boolean = false,
    /** Past the first 60: the model gets it only when it misses its target. */
    val leftOut: Boolean = false,
    /** False when the app shows it greyed out. */
    val enabled: Boolean = true,
) {
    val label: String get() = (text ?: desc).orEmpty().trim()
    val isEditable: Boolean get() = role == "edit_text"
}

/**
 * The snapshot an action was planned on. Kept on the phone (never re-sent) so an incoming step
 * can be checked against exactly what the model saw.
 */
data class SnapshotView(
    val snapshotId: String,
    val packageName: String,
    val elements: List<ViewElement>,
    val screenWidth: Int,
    val screenHeight: Int,
    /** Monotonic capture time, for freshness checks. */
    val capturedAtMs: Long,
    val sensitive: Boolean = false,
    val sensitiveReason: String? = null,
    /** Structural screen signature (loop detection on the server). */
    val signature: String? = null,
    val imeVisible: Boolean = false,
    val fontScale: Float? = null,
    val bluetoothOn: Boolean? = null,
    val dndOn: Boolean? = null,
    /** The page has more items than [elements]. */
    val truncated: Boolean = false,
) {
    private val byId: Map<String, ViewElement> = elements.associateBy { it.id }

    fun element(id: String?): ViewElement? = id?.let { byId[it] }
}

/** Kinds of step the backend may send. Anything else is INVALID. */
enum class StepAction(val wire: String) {
    TAP("tap"),
    LONG_PRESS("long_press"),
    TYPE_TEXT("type_text"),
    SCROLL_UP("scroll_up"),
    SCROLL_DOWN("scroll_down"),
    BACK("back"),
    HOME("home"),
    OPEN_APP("open_app"),
    OPEN_INTENT("open_intent"),
    SLIDER_UP("slider_up"),
    SLIDER_DOWN("slider_down"),

    /** Guide mode: the user turns a wheel (the hour of an alarm) until it shows [ActStep.text]. */
    WHEEL("wheel"),
    WAIT("wait"),
    VISION_TAP("vision_tap"),
    ;

    companion object {
        fun fromWire(value: String?): StepAction? = entries.firstOrNull { it.wire == value }
    }
}

/** One executable step from an `action_step` or `confirm_action` message. */
data class ActStep(
    val action: StepAction,
    val elementId: String? = null,
    val text: String? = null,
    val packageName: String? = null,
    /** Only on the vision rung: normalized point from /vision/ground, validated on the phone. */
    val pointNorm: Pair<Float, Float>? = null,
    val intent: JSONObject? = null,
    val risk: String = "none",
    val label: String? = null,
)

/** What the confirm card shows besides the question, so the user can check every part. */
data class ConfirmDetails(
    val kind: Kind,
    val app: String? = null,
    val to: String? = null,
    val body: String? = null,
    val time: String? = null,
) {
    enum class Kind { SEND, SAVE, PRESS }
}

/** A server command: one or more steps (an action chunk, max 3) planned on one snapshot. */
data class ActCommand(
    val runId: String,
    val commandId: String,
    val snapshotId: String,
    val steps: List<ActStep>,
    val requiresConfirm: Boolean,
    val rung: String,
    val speechText: String,
    val captionText: String,
    val confirmReason: String? = null,
    val details: ConfirmDetails? = null,
    /** Guide mode: the user presses this herself, after checking. */
    val warning: Boolean = false,
)

/** Terminal message for a run. */
data class ActDone(
    val runId: String,
    val outcome: String,
    val speechText: String,
    val captionText: String,
    val reasonCode: String?,
    val teachBackAvailable: Boolean,
    val chips: List<String>,
)

/**
 * The string at [key], or null when it is missing, JSON null or blank. Android's
 * `optString` returns the text "null" for a JSON null, so it is never used on a nullable field.
 */
internal fun JSONObject.textOrNull(key: String): String? =
    if (isNull(key)) null else optString(key).takeIf { it.isNotBlank() }

/** Wire parsing. Malformed input returns null; it never throws. */
object ActionWire {
    const val MAX_CHUNK = 3

    fun parseCommand(obj: JSONObject): ActCommand? = runCatching {
        val type = obj.getString("type")
        if (type != "action_step" && type != "confirm_action") return null
        val stepsArr: JSONArray = obj.optJSONArray("steps") ?: JSONArray().also { arr ->
            obj.optJSONObject("step")?.let { arr.put(it) }
        }
        if (stepsArr.length() == 0 || stepsArr.length() > MAX_CHUNK) return null
        val steps = (0 until stepsArr.length()).map { i -> parseStep(stepsArr.getJSONObject(i)) ?: return null }
        ActCommand(
            runId = obj.getString("run_id"),
            commandId = obj.getString("command_id"),
            snapshotId = obj.getString("snapshot_id"),
            steps = steps,
            requiresConfirm = type == "confirm_action" || obj.optBoolean("requires_confirm", false),
            rung = obj.textOrNull("rung") ?: "tree",
            speechText = obj.textOrNull("speech_text").orEmpty(),
            captionText = obj.textOrNull("caption_text").orEmpty(),
            confirmReason = obj.textOrNull("reason"),
            details = obj.optJSONObject("details")?.let(::parseDetails),
            warning = obj.optBoolean("warning", false),
        )
    }.getOrNull()

    /** Null for a kind this version does not know: the card then shows the spoken question. */
    private fun parseDetails(o: JSONObject): ConfirmDetails? {
        val kind = ConfirmDetails.Kind.values().firstOrNull { it.name.equals(o.optString("kind"), ignoreCase = true) } ?: return null
        return ConfirmDetails(
            kind = kind,
            app = o.textOrNull("app"),
            to = o.textOrNull("to"),
            body = o.textOrNull("body"),
            time = o.textOrNull("when"),
        )
    }

    fun parseStep(o: JSONObject): ActStep? {
        val action = StepAction.fromWire(o.optString("action")) ?: return null
        // Coordinates are accepted only on the vision rung, as a normalized point.
        val point = o.optJSONArray("point_norm")?.let { arr ->
            if (arr.length() != 2) return null
            arr.getDouble(0).toFloat() to arr.getDouble(1).toFloat()
        }
        if (point != null && action != StepAction.VISION_TAP) return null
        for (forbidden in listOf("x", "y", "bounds", "coords", "coordinates", "tap_xy")) {
            if (o.has(forbidden)) return null
        }
        return ActStep(
            action = action,
            elementId = o.textOrNull("element_id"),
            text = if (o.isNull("text")) null else o.optString("text").takeIf { it.isNotEmpty() },
            packageName = o.textOrNull("package"),
            pointNorm = point,
            intent = o.optJSONObject("intent"),
            risk = o.textOrNull("risk") ?: "none",
            label = o.textOrNull("label"),
        )
    }

    fun parseDone(obj: JSONObject): ActDone? = runCatching {
        if (obj.getString("type") != "action_done") return null
        val chips = obj.optJSONArray("chips")
        ActDone(
            runId = obj.textOrNull("run_id").orEmpty(),
            outcome = obj.getString("outcome"),
            speechText = obj.textOrNull("speech_text").orEmpty(),
            captionText = obj.textOrNull("caption_text").orEmpty(),
            reasonCode = obj.textOrNull("reason_code"),
            teachBackAvailable = obj.optBoolean("teach_back_available", false),
            chips = if (chips == null) emptyList() else (0 until chips.length()).map { chips.getString(it) },
        )
    }.getOrNull()

    /** Element list in the backend's ScreenSnapshot shape (ids, roles, labels, bounds only). */
    fun snapshotJson(view: SnapshotView, canScrollDown: Boolean = false): JSONObject {
        val els = JSONArray()
        for (e in view.elements) {
            els.put(
                JSONObject()
                    .put("id", e.id)
                    .put("role", e.role)
                    .put("text", e.text ?: JSONObject.NULL)
                    .put("desc", e.desc ?: JSONObject.NULL)
                    .put("clickable", e.clickable)
                    .put("scrollable", e.scrollable)
                    .put("clickable_ancestor_id", e.clickableAncestorId ?: JSONObject.NULL)
                    .put("visible", e.visible)
                    .put("in_list", e.inList)
                    .put("left_out", e.leftOut)
                    .put("region", region(e.boundsNorm))
                    .put("checked", e.checked ?: JSONObject.NULL)
                    .put("bounds_norm", JSONArray(e.boundsNorm.map { it.toDouble() }))
                    .apply { if (!e.enabled) put("disabled", true) },
            )
        }
        return JSONObject()
            .put("snapshot_id", view.snapshotId)
            .put("package", view.packageName)
            .put("sensitive", view.sensitive)
            .put("screen_signature", view.signature ?: JSONObject.NULL)
            .put("keyboard_visible", view.imeVisible)
            .apply {
                if (!view.sensitive && view.packageName == "com.android.settings") {
                    view.fontScale?.let { put("font_scale", it.toDouble()) }
                    view.bluetoothOn?.let { put("bluetooth_on", it) }
                    view.dndOn?.let { put("dnd_on", it) }
                }
            }
            .put("truncated", view.truncated)
            .put("can_scroll_down", canScrollDown)
            .put("elements", els)
    }

    private fun region(b: List<Float>): String {
        val cx = ((b.getOrElse(0) { 0f } + b.getOrElse(2) { 0f }) / 2f)
        val cy = ((b.getOrElse(1) { 0f } + b.getOrElse(3) { 0f }) / 2f)
        val col = when { cx < 1f / 3 -> "left"; cx < 2f / 3 -> "center"; else -> "right" }
        val row = when { cy < 1f / 3 -> "top"; cy < 2f / 3 -> "middle"; else -> "bottom" }
        return "${row}_$col"
    }
}
