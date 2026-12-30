package ai.saarthi.action.core

import org.json.JSONObject

/** A redacted screen as the on-phone routes read it. Names are compared in lower case. */
class LocalPage(json: JSONObject) {
    val id: String = json.optString("snapshot_id")
    val app: String = json.optString("package")
    val sensitive: Boolean = json.optBoolean("sensitive", true)
    val keyboard: Boolean = json.optBoolean("keyboard_visible")
    val canScroll: Boolean = json.optBoolean("can_scroll_down")
    val truncated: Boolean = json.optBoolean("truncated")
    val fontScale: Double? = json.optDouble("font_scale").takeUnless { it.isNaN() }
    val bluetoothOn: Boolean? = json.opt("bluetooth_on") as? Boolean
    val dndOn: Boolean? = json.opt("dnd_on") as? Boolean

    /** What can be seen. Ids are those of the snapshot. */
    val shown: List<ViewElement> = json.optJSONArray("elements").let { all ->
        (0 until (all?.length() ?: 0)).mapNotNull { all?.optJSONObject(it) }.mapNotNull(::read).filter { it.visible }
    }

    private fun read(o: JSONObject): ViewElement? {
        val b = o.optJSONArray("bounds_norm")?.takeIf { it.length() == 4 } ?: return null
        return ViewElement(
            id = o.optString("id"), role = o.optString("role"), text = o.textOrNull("text"), desc = o.textOrNull("desc"),
            clickable = o.optBoolean("clickable"), visible = o.optBoolean("visible"),
            boundsNorm = List(4) { b.optDouble(it).toFloat() }, clickableAncestorId = o.textOrNull("clickable_ancestor_id"),
            scrollable = o.optBoolean("scrollable"), checked = o.opt("checked") as? Boolean,
            inList = o.optBoolean("in_list"), enabled = !o.optBoolean("disabled"),
        )
    }

    fun names(e: ViewElement): Set<String> = listOfNotNull(e.text, e.desc).map { it.trim().lowercase() }.filter { it.isNotEmpty() }.toSet()

    fun has(names: Set<String>): Boolean = shown.any { e -> names(e).any { it in names } }

    fun named(names: Set<String>): List<ViewElement> = shown.filter { e -> names(e).any { it in names } }

    /** The control that a press on [e] reaches. */
    fun pressable(e: ViewElement): ViewElement = if (e.clickable) e else shown.firstOrNull { it.id == e.clickableAncestorId && it.clickable } ?: e

    private fun isSwitch(e: ViewElement) = e.role == "switch" || e.role == "checkbox"

    /**
     * The one switch in the row with one of these names. Its place alone never identifies it. A page
     * may leave out the state of a switch that is off.
     */
    fun switchOf(names: Set<String>): ViewElement? {
        val rows = named(names).map { pressable(it).id }.toSet()
        val found = shown.filter { isSwitch(it) && (it.id in rows || (it.clickableAncestorId != null && it.clickableAncestorId in rows)) }
        if (found.isNotEmpty()) return found.singleOrNull()
        // Some pages show only a heading and one switch that says its state.
        val (title, state) = shown.takeIf { it.size == 2 } ?: return null
        return state.takeIf {
            title in named(names) && !title.clickable && !title.inList && state.role == "switch" && !state.inList &&
                state.checked != null && names(state) == setOf(if (state.checked) "on" else "off")
        }
    }

    /** A row that says "On" or "Off" in words and opens a page of its own, and which of the two. */
    fun writtenState(names: Set<String>): Pair<ViewElement, Boolean>? = named(names).mapNotNull { name ->
        val row = pressable(name).takeIf { it.clickable } ?: return@mapNotNull null
        val parts = shown.filter { it.clickableAncestorId == row.id }
        val states = parts.flatMap(::names).filter { it == "on" || it == "off" }
        if (states.size == 1 && parts.none(::isSwitch)) row to (states.single() == "on") else null
    }.distinctBy { it.first.id }.singleOrNull()

    /** The one row of a list with one of these names: never the title of the page, never a switch. */
    fun row(names: Set<String>): ViewElement? {
        val found = named(names).filter { it.inList && it.enabled }.map(::pressable).distinctBy { it.id }.singleOrNull() ?: return null
        val holdsSwitch = shown.any { isSwitch(it) && it.clickableAncestorId == found.id }
        return found.takeIf { it.clickable && it.enabled && !isSwitch(it) && !holdsSwitch }
    }

    /** What the user reads on [target], as far as it is one of [names]. */
    fun nameOf(target: ViewElement, names: Set<String>): String =
        named(names).firstOrNull { it.id == target.id || it.clickableAncestorId == target.id }?.label ?: target.label

    /**
     * The page has one of these titles. A title is outside the list and near the top. A folding title
     * bar wraps it in a control of the same size: then it must be the first text, under a Back button.
     */
    fun titled(names: Set<String>): Boolean {
        val first = shown.firstOrNull { it.role == "text" && it.text != null }
        return shown.any { e ->
            val (left, top, right, bottom) = e.boundsNorm
            if (e.role != "text" || e.clickable || e.inList || top !in 0f..TITLE_TOP || bottom <= top) return@any false
            if (e.text?.trim()?.lowercase() !in names) return@any false
            val wrapper = e.clickableAncestorId ?: return@any true
            e === first && bottom <= BAR_BOTTOM && right - left < BAR_WIDTH &&
                shown.any { it.id == wrapper && it.role == "other" && !it.inList && it.boundsNorm == e.boundsNorm } &&
                shown.any { it.clickable && it.boundsNorm[3] <= BACK_BOTTOM && names(it).any { n -> n == "back" || n == "navigate up" } }
        }
    }

    private companion object {
        const val TITLE_TOP = 0.24f
        const val BAR_BOTTOM = 0.18f
        const val BAR_WIDTH = 0.88f
        const val BACK_BOTTOM = 0.15f
    }
}
