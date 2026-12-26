package ai.saarthi.screen

import ai.saarthi.screen.ScreenNormalizer.RawNode

/**
 * Some apps (React Native) wrap a text field in a plain box with a description, and the field itself
 * is not in the list. Android still knows which field the keyboard types into: the smallest item
 * around that place is the text field.
 */
object FocusedField {
    /** [bounds]: the place of the editable field that has the keyboard, on the 0..1 scale. */
    fun mark(nodes: List<RawNode>, bounds: List<Double>, password: Boolean): List<RawNode> {
        if (bounds.size != 4 || bounds[2] <= bounds[0] || bounds[3] <= bounds[1]) return nodes
        val x = (bounds[0] + bounds[2]) / 2
        val y = (bounds[1] + bounds[3]) / 2
        val here = nodes.withIndex().filter { (_, n) -> n.visible && n.boundsNorm.size == 4 && holds(n.boundsNorm, x, y) }
        if (!password && here.any { (_, n) -> n.role == "edit_text" }) return nodes
        val box = here.filter { (_, n) -> area(n.boundsNorm) <= MAX_FIELD_AREA && !n.checkedOrSwitch() }
            .minByOrNull { (_, n) -> area(n.boundsNorm) }
        val field = box?.value?.copy(role = "edit_text", editable = true, isPassword = password)
        if (box == null || field == null) {
            return nodes + RawNode(
                text = null, desc = null, viewId = null, role = "edit_text", boundsNorm = bounds, clickable = true,
                checked = null, visible = true, isPassword = password, editable = true,
            )
        }
        return nodes.toMutableList().also { it[box.index] = field }
    }

    /**
     * A page the app draws itself (Flutter) has no text field at all, only an item described as one.
     * It counts only while the keyboard is typing into this app, and only when there is one.
     */
    fun markDescribed(nodes: List<RawNode>, password: Boolean): List<RawNode> {
        if (nodes.any { it.visible && it.role == "edit_text" }) return nodes
        val at = nodes.indices.filter { nodes[it].visible && DESCRIBED.containsMatchIn("${nodes[it].text.orEmpty()} ${nodes[it].desc.orEmpty()}") }
            .singleOrNull() ?: return nodes
        return nodes.mapIndexed { i, n -> if (i == at) n.copy(role = "edit_text", editable = true, isPassword = password) else n }
    }

    private val DESCRIBED = Regex("""\b(input|text|edit|search) ?(field|box)\b""", RegexOption.IGNORE_CASE)

    private fun RawNode.checkedOrSwitch() = role == "switch" || role == "checkbox" || role == "radio"

    private fun holds(b: List<Double>, x: Double, y: Double) = x in b[0]..b[2] && y in b[1]..b[3]

    private fun area(b: List<Double>) = (b[2] - b[0]) * (b[3] - b[1])

    private const val MAX_FIELD_AREA = 0.25
}
