package ai.saarthi.resolve

import ai.saarthi.net.model.NodeMatcherDto
import ai.saarthi.net.model.ScreenSpecDto
import ai.saarthi.net.model.optStringOrNull
import ai.saarthi.screen.ScreenSnapshot
import ai.saarthi.screen.SignatureScorer
import org.json.JSONObject

/**
 * v2 postcondition (Guidance Engine v2, Phase 1/5): what must be true after a correct action,
 * evaluated on-device against a settled [ScreenSnapshot]. Legacy forms (any_of_labels,
 * element_state, row_subtitle, package) are wrapped in [Legacy] and reuse [PostconditionEvaluator].
 */
sealed class PostSpec {
    data class Legacy(val condition: PostconditionEvaluator.Postcondition) : PostSpec()
    data class Screen(val spec: ScreenSpecDto) : PostSpec()
    data class Dialog(val spec: ScreenSpecDto) : PostSpec()
    data class InPlace(val nodeState: NodeMatcherDto?) : PostSpec()
    data class TextEntered(val target: NodeMatcherDto?) : PostSpec()
    data class AnyOf(val options: List<PostSpec>) : PostSpec()
    /** A setting the phone reads for itself, so no screen has to show it. */
    data class DeviceState(val device: Device, val want: Want, val seconds: Int?) : PostSpec()

    enum class Device { WIFI, BLUETOOTH, TORCH, SCREEN_TIMEOUT }
    enum class Want { ON, OFF, CHANGED }

    /** True when the action changes state on the same screen (toggle / typing) rather than navigating. */
    val isInPlace: Boolean
        get() = when (this) {
            is InPlace, is TextEntered -> true
            is Legacy -> condition is PostconditionEvaluator.Postcondition.ElementState && condition.checked != null
            is AnyOf -> options.isNotEmpty() && options.all { it.isInPlace }
            else -> false
        }

    /**
     * True only for the phone's own state: a setting it reads, or the position of a switch. Words
     * on a screen prove nothing: "Screen timeout" is a menu row before it is ever changed.
     */
    val provesGoal: Boolean
        get() = when (this) {
            is DeviceState -> true
            is Legacy -> condition is PostconditionEvaluator.Postcondition.ElementState && condition.checked != null
            is InPlace -> nodeState?.checked != null
            is AnyOf -> options.isNotEmpty() && options.all { it.provesGoal }
            is Screen, is Dialog, is TextEntered -> false
        }

    companion object {
        fun fromJsonString(raw: String?): PostSpec? =
            raw?.takeIf { it.isNotBlank() }?.let { runCatching { fromJson(JSONObject(it)) }.getOrNull() }

        fun fromJson(obj: JSONObject?): PostSpec? {
            if (obj == null) return null
            return when (obj.optStringOrNull("type")?.uppercase()) {
                "SCREEN" -> ScreenSpecDto.fromJson(obj.optJSONObject("screen"))?.let(::Screen)
                "DIALOG" -> ScreenSpecDto.fromJson(obj.optJSONObject("screen"))?.let(::Dialog)
                "IN_PLACE" -> InPlace(NodeMatcherDto.fromJson(obj.optJSONObject("node_state")))
                "TEXT_ENTERED" -> TextEntered(NodeMatcherDto.fromJson(obj.optJSONObject("target")))
                "DEVICE_STATE" -> {
                    val device = Device.entries.firstOrNull { it.name.equals(obj.optStringOrNull("device"), ignoreCase = true) }
                    val want = Want.entries.firstOrNull { it.name.equals(obj.optStringOrNull("want"), ignoreCase = true) }
                    val seconds = obj.optInt("seconds", 0).takeIf { it > 0 }
                    if (device == null || want == null) null else DeviceState(device, want, seconds)
                }
                "ANY_OF" -> {
                    val arr = obj.optJSONArray("any_of") ?: return null
                    val opts = (0 until arr.length()).mapNotNull { fromJson(arr.optJSONObject(it)) }
                    if (opts.isEmpty()) null else AnyOf(opts)
                }
                else -> PostconditionEvaluator.fromJson(obj)?.let(::Legacy)
            }
        }
    }
}

/** Evidence the snapshot alone cannot carry. */
data class PostContext(
    val textEntered: Boolean = false,
    val targetCheckedBefore: Boolean? = null,
    val targetCheckedNow: Boolean? = null,
    /** Whether the setting in a [PostSpec.DeviceState] is as asked; null when it could not be read. */
    val deviceGoalMet: Boolean? = null,
)

object PostSpecEvaluator {

    fun holds(post: PostSpec, snap: ScreenSnapshot, ctx: PostContext = PostContext()): Boolean = when (post) {
        is PostSpec.Legacy -> legacyHolds(post.condition, snap)
        is PostSpec.Screen -> !snap.isOverlayWindowOnTop && SignatureScorer.score(post.spec, snap).band == SignatureScorer.Band.MATCH
        is PostSpec.Dialog -> snap.isOverlayWindowOnTop && SignatureScorer.score(post.spec, snap).band == SignatureScorer.Band.MATCH
        is PostSpec.InPlace -> {
            val matcher = post.nodeState
            if (matcher != null) {
                snap.appNodes().any { SignatureScorer.nodeMatches(matcher, it) }
            } else {
                ctx.targetCheckedBefore != null && ctx.targetCheckedNow != null && ctx.targetCheckedBefore != ctx.targetCheckedNow
            }
        }
        is PostSpec.TextEntered -> ctx.textEntered
        is PostSpec.DeviceState -> ctx.deviceGoalMet == true
        is PostSpec.AnyOf -> post.options.any { holds(it, snap, ctx) }
    }

    private fun legacyHolds(c: PostconditionEvaluator.Postcondition, snap: ScreenSnapshot): Boolean = when (c) {
        is PostconditionEvaluator.Postcondition.PackageOnly ->
            PostconditionEvaluator.matchesPackage(snap.packageName, c.packageName)
        is PostconditionEvaluator.Postcondition.ElementState ->
            PostconditionEvaluator.evaluate(c, snap.toResolverSnapshot()) || toggleRowHolds(c, snap)
        else -> PostconditionEvaluator.evaluate(c, snap.toResolverSnapshot())
    }

    /**
     * Real Settings rows put the label on a sibling TextView and the checked state on an
     * unlabeled Switch. Accept a checkable node that shares the label's row (same clickable
     * ancestor or parent, or vertically overlapping) with the wanted role/checked state.
     */
    private fun toggleRowHolds(c: PostconditionEvaluator.Postcondition.ElementState, snap: ScreenSnapshot): Boolean {
        val pkg = c.packageName
        if (pkg != null && !PostconditionEvaluator.matchesPackage(snap.packageName, pkg)) return false
        val nodes = snap.appNodes().filter { it.visible }
        val labels = nodes.filter { SignatureScorer.labelMatches(c.labelAny, listOfNotNull(it.text, it.desc)) }
        if (labels.isEmpty()) return false
        val toggles = nodes.filter { it.checked != null && (c.role == null || SignatureScorer.roleMatches(c.role, it.role)) }
        return labels.any { label ->
            toggles.any { t ->
                SignatureScorer.sameRow(label, t) && (c.checked == null || t.checked == c.checked)
            }
        }
    }
}
