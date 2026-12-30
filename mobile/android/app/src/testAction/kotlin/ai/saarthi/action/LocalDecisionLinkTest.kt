package ai.saarthi.action

import ai.saarthi.action.core.ActionWire
import ai.saarthi.action.core.IntentPlans
import ai.saarthi.action.core.LocalDecisionLink
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class LocalDecisionLinkTest {
    private val replies = mutableListOf<JSONObject>()
    private fun link(goal: String, guide: Boolean = true) =
        LocalDecisionLink.create(goal, "en", guide) { replies.add(it) }
    private fun view(id: String, title: String = "", list: Boolean = false) = JSONObject()
        .put("snapshot_id", id).put("sensitive", false).put("package", "com.android.settings")
        .put("elements", JSONArray().put(JSONObject().put("role", "text").put("visible", true)
            .put("in_list", list).put("text", title).put("bounds_norm", JSONArray("[0,0.04,1,0.11]"))))
    private fun start(screen: JSONObject) = JSONObject().put("type", "action_start").put("screen", screen)
    private fun result(screen: JSONObject): JSONObject {
        val cmd = requireNotNull(ActionWire.parseCommand(replies.last()))
        return JSONObject().put("type", "action_result").put("screen", screen)
            .put("run_id", cmd.runId).put("command_id", cmd.commandId)
            .put("executed", 1).put("outcome", "DONE")
    }

    @Test fun onlyWholePageRequestsUseLocalIntents() {
        for (goal in listOf("Open display settings and turn it up", "open storage and delete files",
            "Do not turn on torch", "show battery level", "open date")) {
            assertNull(link(goal))
        }
        for (page in listOf("Display", "Battery", "WiFi", "Sound", "Storage", "Location", "Accessibility",
            "Do not disturb", "Date and time", "About phone", "Bluetooth")) {
            link("Open $page settings")!!.send(start(view("one")))
            val cmd = replies.last().getJSONArray("steps").getJSONObject(0)
            assertTrue(cmd.getJSONObject("intent").getString("action") in IntentPlans.SETTINGS_ACTIONS)
        }
    }

    @Test fun titleOnlyInAllowedAppAndNeverAList() {
        for (guide in listOf(true, false)) {
            val l = link("show me storage", guide)!!
            l.send(start(view("one", "Storage", true)))
            l.send(result(view("two", "Storage").put("package", "com.example.other")))
            assertEquals("wait", replies.last().getJSONArray("steps").getJSONObject(0).getString("action"))
            l.send(result(view("three", "Storage")))
            assertEquals("done", ActionWire.parseDone(replies.last())!!.outcome)
        }
    }

    @Test fun stalePrivateOrUnconfirmedNeverFinish() {
        for (next in listOf(view("one", "Battery"), view("two", "Battery").put("sensitive", true), view("two", "Battery"))) {
            val l = link("Open battery page")!!
            l.send(start(view("one")))
            val answer = result(next)
            if (!next.optBoolean("sensitive") && next.optString("snapshot_id") == "two") answer.put("executed", 0)
            l.send(answer)
            assertEquals("failed", ActionWire.parseDone(replies.last())!!.outcome)
        }
    }

    @Test fun stopInvalidatesLateReceipt() {
        val l = link("turn on flashlight")!!
        l.send(start(view("one")))
        val late = result(view("two"))
        l.send(JSONObject().put("type", "action_control").put("command", "STOP"))
        l.send(late)
        assertEquals(1, replies.size)
    }

    @Test fun pageTitleInsideCollapsibleToolbarNeedsIndependentNavigationEvidence() {
        for (back in listOf(false, true)) {
            val l = link("open storage settings")!!
            val screen = view("new", "Storage space").put("package", "com.miui.securitycenter")
            val items = screen.getJSONArray("elements")
            val title = items.getJSONObject(0).put("clickable_ancestor_id", "bar")
                .put("bounds_norm", JSONArray("[0.05,0.11,0.65,0.16]"))
            items.put(JSONObject().put("role", "other").put("id", "bar").put("visible", true).put("clickable", true)
                .put("bounds_norm", title.getJSONArray("bounds_norm")))
            if (back) items.put(JSONObject().put("visible", true).put("clickable", true)
                .put("desc", "Back").put("bounds_norm", JSONArray("[0.05,0.05,0.16,0.10]")))
            l.send(start(view("old")))
            l.send(result(screen))
            if (back) assertEquals("done", ActionWire.parseDone(replies.last())!!.outcome)
            else assertEquals("wait", replies.last().getJSONArray("steps").getJSONObject(0).getString("action"))
        }
    }
}
