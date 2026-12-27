package ai.saarthi.action.core

import java.util.Locale

/** Log words for a control: where it is, and a name that cannot be read back. */
object StepLog {
    fun target(element: ViewElement?): Map<String, Any?> =
        mapOf("role" to element?.role, "label" to masked(element?.label), "place" to place(element?.boundsNorm))

    /** "Text size" becomes "T8": the first letter and the length. */
    fun masked(label: String?): String = if (label.isNullOrEmpty()) "-" else "${label.first()}${label.length}"

    fun place(boundsNorm: List<Float>?): String =
        boundsNorm?.joinToString(",") { String.format(Locale.ROOT, "%.3f", it) } ?: "-"
}
