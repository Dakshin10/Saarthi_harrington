package ai.saarthi.action

import ai.saarthi.action.core.StepLog
import ai.saarthi.action.core.ViewElement
import org.junit.Assert.assertEquals
import org.junit.Test

class StepLogTest {
    @Test
    fun `a control is logged by its place and not by its name`() {
        val el = ViewElement("e1", "button", "Text size", null, clickable = true, visible = true, boundsNorm = listOf(0.1f, 0.2f, 0.9f, 0.25f))
        assertEquals(mapOf("role" to "button", "label" to "T9", "place" to "0.100,0.200,0.900,0.250"), StepLog.target(el))
    }

    @Test
    fun `a step without a control has no place`() {
        assertEquals(mapOf("role" to null, "label" to "-", "place" to "-"), StepLog.target(null))
    }
}
