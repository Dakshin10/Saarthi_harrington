package ai.saarthi.mode

import ai.saarthi.resolve.ClickAttributor
import android.graphics.Rect
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo

/** Something the user did in another app. Kept on the phone: never logged and never sent. */
sealed class UserEvent {
    data class Clicked(val source: ClickAttributor.ClickSource) : UserEvent()

    /** The whole text of the field now. Password fields are never reported. */
    data class Typed(val text: String) : UserEvent()

    data object Scrolled : UserEvent()
}

/** Reads a [UserEvent] from an accessibility event. Read-only. */
object UserEvents {
    private const val MAX_DEPTH = 2
    private const val MAX_NODES = 40

    /** Null when the event says nothing useful, or its view is gone already. */
    fun of(event: AccessibilityEvent, screenWidth: Int, screenHeight: Int): UserEvent? =
        runCatching { read(event, screenWidth, screenHeight) }.getOrNull()

    private fun read(event: AccessibilityEvent, screenWidth: Int, screenHeight: Int): UserEvent? = when (event.eventType) {
        AccessibilityEvent.TYPE_VIEW_CLICKED, AccessibilityEvent.TYPE_VIEW_LONG_CLICKED -> clicked(event, screenWidth, screenHeight)
        AccessibilityEvent.TYPE_VIEW_TEXT_CHANGED ->
            if (event.isPassword) null else UserEvent.Typed(event.text.joinToString(" ") { it?.toString().orEmpty() })
        AccessibilityEvent.TYPE_VIEW_SCROLLED -> UserEvent.Scrolled
        else -> null
    }

    private fun clicked(event: AccessibilityEvent, screenWidth: Int, screenHeight: Int): UserEvent? {
        val source = event.source
        // The keyboard and the system's own bars are not the page.
        if (event.packageName == "com.android.systemui") return null
        if (source?.window?.type == AccessibilityWindowInfo.TYPE_INPUT_METHOD) return null
        val rect = Rect().also { source?.getBoundsInScreen(it) }
        val w = screenWidth.coerceAtLeast(1).toFloat()
        val h = screenHeight.coerceAtLeast(1).toFloat()
        val texts = mutableListOf<String>()
        event.text.forEach { add(it, texts) }
        add(event.contentDescription, texts)
        source?.let { collect(it, texts) }
        return UserEvent.Clicked(
            ClickAttributor.ClickSource(
                resourceId = source?.viewIdResourceName,
                texts = texts.distinct(),
                boundsNorm = if (rect.isEmpty) null else listOf(rect.left / w, rect.top / h, rect.right / w, rect.bottom / h),
                clickable = source?.isClickable == true,
            ),
        )
    }

    private fun add(text: CharSequence?, out: MutableList<String>) {
        text?.toString()?.trim()?.takeIf { it.isNotEmpty() }?.let(out::add)
    }

    /** The words on the clicked row. Every child is a call to the other app, so few are read. */
    private fun collect(root: AccessibilityNodeInfo, out: MutableList<String>) {
        var level = listOf(root)
        var read = 0
        for (depth in 0..MAX_DEPTH) {
            val next = mutableListOf<AccessibilityNodeInfo>()
            for (node in level) {
                add(node.text, out)
                add(node.contentDescription, out)
                if (depth == MAX_DEPTH) continue
                for (i in 0 until node.childCount) {
                    if (read++ >= MAX_NODES) break
                    node.getChild(i)?.let(next::add)
                }
            }
            level = next
        }
    }
}
