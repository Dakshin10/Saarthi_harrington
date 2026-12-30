package ai.saarthi.action

import ai.saarthi.action.core.ActionExecutor
import ai.saarthi.action.core.ActionKey
import ai.saarthi.action.core.ActionLink
import ai.saarthi.action.core.ActionRunCore
import ai.saarthi.action.core.ConfirmAnswer
import ai.saarthi.action.core.IntentLauncher
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.SnapshotView
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * A fake phone: screens change when the right control is tapped, text is typed into fields, apps
 * and intents open screens. Taps are resolved by point, exactly like a real touch.
 */
private class FakeDevice(private val screens: Map<String, SnapshotView>, start: String) :
    ActionExecutor, IntentLauncher {
    var current = start
    val log = mutableListOf<String>()
    var holdTaps = false
    val held = mutableListOf<(Outcome) -> Unit>()
    var released = 0

    /** (screen, label or "app:pkg" / "intent:KIND") -> next screen. */
    val transitions = mutableMapOf<Pair<String, String>, String>()

    override val screenWidth = 1080
    override val screenHeight = 2400

    fun view(at: Long) = screens.getValue(current).copy(snapshotId = "$current@$at", capturedAtMs = at)

    override fun canControl() = true

    override fun tap(x: Float, y: Float, done: (Outcome) -> Unit) {
        val v = screens.getValue(current)
        val hit = v.elements.lastOrNull { e ->
            val b = e.boundsNorm
            x / screenWidth in b[0]..b[2] && y / screenHeight in b[1]..b[3]
        }
        log += "tap:${hit?.label ?: "nothing"}"
        if (holdTaps) {
            held += done
            return
        }
        hit?.let { transitions[current to it.label] }?.let { current = it }
        done(Outcome.DONE)
    }

    override fun longPress(x: Float, y: Float, done: (Outcome) -> Unit) = tap(x, y, done)

    override fun swipe(x1: Float, y1: Float, x2: Float, y2: Float, done: (Outcome) -> Unit) {
        log += "swipe"
        done(Outcome.DONE)
    }

    override fun typeText(text: String, done: (Outcome) -> Unit) {
        log += "type:$text"
        transitions[current to "type"]?.let { current = it }
        done(Outcome.DONE)
    }

    override fun key(key: ActionKey, done: (Outcome) -> Unit) = done(Outcome.DONE)

    override fun globalBack(done: (Outcome) -> Unit) = done(Outcome.DONE)

    override fun globalHome(done: (Outcome) -> Unit) = done(Outcome.DONE)

    override fun releaseAll() {
        released++
    }

    override fun openApp(packageName: String): Boolean {
        log += "open:$packageName"
        transitions[current to "app:$packageName"]?.let { current = it }
        return true
    }

    override fun openIntent(spec: Map<String, Any?>): Boolean {
        log += "intent:${spec["kind"]}"
        transitions[current to "intent:${spec["kind"]}"]?.let { current = it }
        return true
    }
}

/**
 * A scripted backend: answers each phone message with the next scripted reply (after a network
 * delay on the manual clock), checks the phone's protocol, and records what it received.
 */
private class ScriptedBackend(private val sched: ManualScheduler, private val core: () -> ActionRunCore) : ActionLink {
    val received = mutableListOf<JSONObject>()
    private val script = ArrayDeque<(JSONObject) -> JSONObject?>()
    private var lastSeq = 0
    private var commands = 0

    fun then(reply: (JSONObject) -> JSONObject?) = apply { script += reply }

    override fun send(message: JSONObject) {
        val seq = message.getInt("seq")
        assertTrue("seq must increase", seq > lastSeq)
        lastSeq = seq
        received += message
        val next = script.removeFirstOrNull() ?: return
        val reply = next(message) ?: return
        sched.post(150) { core().onServerMessage(reply) }
    }

    fun step(snapshotIdFrom: JSONObject, vararg steps: JSONObject, confirm: Boolean = false, say: String = "") =
        JSONObject()
            .put("type", if (confirm) "confirm_action" else "action_step")
            .put("run_id", "run_w")
            .put("command_id", "run_w.c${++commands}")
            .put("snapshot_id", snapshotIdFrom.getJSONObject("screen").getString("snapshot_id"))
            .put("rung", "tree")
            .put("steps", JSONArray(steps.toList()))
            .put("requires_confirm", confirm)
            .put("speech_text", say)
            .put("caption_text", say)

    fun done(outcome: String, speech: String) = JSONObject()
        .put("type", "action_done").put("run_id", "run_w").put("outcome", outcome)
        .put("reason_code", "x").put("speech_text", speech).put("caption_text", speech)
}

class ActionIntegrationTest {
    private fun tap(id: String, label: String) = JSONObject().put("action", "tap").put("element_id", id).put("label", label)

    private val screens = mapOf(
        "home" to view("home", "com.android.launcher", el("e0", "Phone", row = 0), el("e1", "WhatsApp", row = 1)),
        "chats" to view("chats", "com.whatsapp", el("e0", "Search", row = 0), el("e1", "Ravi", role = "list_item", row = 2), el("e2", "Amma", role = "list_item", row = 3)),
        "chat" to view(
            "chat", "com.whatsapp",
            el("e0", "Ravi", role = "text", row = 0, clickable = false),
            el("e1", "Type a message", role = "edit_text", row = 5),
            el("e2", "Send", role = "image_button", row = 6),
        ),
        "typed" to view(
            "typed", "com.whatsapp",
            el("e0", "Ravi", role = "text", row = 0, clickable = false),
            el("e1", "good morning", role = "edit_text", row = 5),
            el("e2", "Send", role = "image_button", row = 6),
        ),
        "sent" to view("sent", "com.whatsapp", el("e0", "good morning", role = "text", row = 4, clickable = false)),
    )

    private fun device() = FakeDevice(screens, "home").apply {
        transitions["home" to "app:com.whatsapp"] = "chats"
        transitions["chats" to "Ravi"] = "chat"
        transitions["chat" to "type"] = "typed"
        transitions["typed" to "Send"] = "sent" // must never happen in these tests
    }

    private class Harness(val dev: FakeDevice, val prompter: ScriptedPrompter) {
        val sched = ManualScheduler()
        val ui = RecordingUi()
        lateinit var core: ActionRunCore
        val backend = ScriptedBackend(sched) { core }
        var seq = 0

        init {
            core = ActionRunCore(
                executor = dev,
                screen = { dev.view(sched.now) },
                link = backend,
                prompter = prompter,
                ui = ui,
                launcher = dev,
                scheduler = sched,
                nextSeq = { ++seq },
            )
        }
    }

    @Test
    fun whatsappGoodMorningStopsAtTheConfirmAndNeverSends() {
        val prompter = ScriptedPrompter(answer = ConfirmAnswer.DENIED)
        val h = Harness(device(), prompter)
        val b = h.backend
        b.then { start -> b.step(start, JSONObject().put("action", "open_app").put("package", "com.whatsapp"), say = "Opening WhatsApp") }
            .then { r -> b.step(r, tap("e1", "Ravi")) }
            .then { r ->
                // Type, then Send in one chunk: the phone must cut the chunk before Send.
                b.step(r, JSONObject().put("action", "type_text").put("element_id", "e1").put("text", "good morning"), tap("e2", "Send"))
            }
            .then { r ->
                assertEquals(1, r.getInt("executed"))
                b.step(r, tap("e2", "Send"), confirm = true, say = "Send good morning to Ravi?")
            }
            .then { r ->
                assertEquals("REFUSED", r.getString("outcome"))
                assertEquals("denied", r.getString("confirm"))
                b.done("stopped", "Okay, I did not do it.")
            }

        assertTrue(h.core.start("send good morning to Ravi on WhatsApp", "en", false, "2026-12-18", 330))
        h.sched.drain(60_000)

        assertEquals(listOf("open:com.whatsapp", "tap:Ravi", "tap:Type a message", "type:good morning"), h.dev.log)
        assertEquals("typed", h.dev.current) // never "sent"
        assertEquals(1, prompter.asked.size)
        assertEquals(ActionRunCore.State.STOPPED, h.core.state)
        assertTrue(h.ui.events.last().startsWith("stopped:"))
        val types = b.received.map { it.getString("type") }
        assertEquals(listOf("action_start", "action_result", "action_result", "action_result", "action_result"), types)
        // Refusal is terminal. It must not capture another screen.
        assertTrue(b.received.last().isNull("screen"))
        b.received.drop(1).dropLast(1).forEach { r ->
            val els = r.getJSONObject("screen").getJSONArray("elements")
            assertFalse(els.getJSONObject(0).has("bounds"))
        }
    }

    @Test
    fun stopPressMidRunHaltsEverything() {
        val prompter = ScriptedPrompter()
        val dev = device().apply { holdTaps = true }
        val h = Harness(dev, prompter)
        val b = h.backend
        b.then { start -> b.step(start, JSONObject().put("action", "open_app").put("package", "com.whatsapp")) }
            .then { r -> b.step(r, tap("e1", "Ravi"), tap("e0", "Search")) }

        h.core.start("open Ravi's chat", "hi", false, "2026-12-18", 330)
        h.sched.drain(5_000) // the tap on Ravi is now in flight (held by the fake)
        assertEquals(listOf("open:com.whatsapp", "tap:Ravi"), dev.log)

        h.core.stop() // the user presses Stop

        assertEquals("stopped:रोक दिया।", h.ui.events.last())
        assertEquals(1, dev.released)
        assertEquals("STOP", b.received.last().getString("command"))
        // The held tap completes late: ignored, no second step, no result.
        dev.holdTaps = false
        dev.held.single()(Outcome.DONE)
        h.sched.drain(60_000)
        assertEquals(listOf("open:com.whatsapp", "tap:Ravi"), dev.log)
        assertEquals(1, b.received.count { it.getString("type") == "action_result" })
        assertEquals(ActionRunCore.State.STOPPED, h.core.state)
    }

    @Test
    fun calendarEntryStopsAtSaveWhenTheUserSaysNo() {
        val editor = view("editor", "com.google.android.calendar", el("e0", "Cancel", row = 0), el("e1", "Save", row = 1), el("e2", "Mother's birthday", role = "edit_text", row = 3))
        val dev = FakeDevice(screens + ("editor" to editor), "home").apply { transitions["home" to "intent:OPEN_CALENDAR_EVENT"] = "editor" }
        val prompter = ScriptedPrompter(answer = ConfirmAnswer.DENIED)
        val h = Harness(dev, prompter)
        val b = h.backend
        val spec = JSONObject().put("kind", "OPEN_CALENDAR_EVENT").put("title", "Mother's birthday").put("date", "2027-03-14").put("time", "09:00")
        b.then { start -> b.step(start, JSONObject().put("action", "open_intent").put("intent", spec)) }
            .then { r -> b.step(r, tap("e1", "Save").put("risk", "medium"), confirm = true) }
            .then { b.done("stopped", "Okay, I did not do it.") }

        h.core.start("Add Mother's birthday on 14 March at 9 am", "en", false, "2026-12-18", 330)
        h.sched.drain(60_000)

        assertEquals(listOf("intent:OPEN_CALENDAR_EVENT"), dev.log) // Save never tapped
        assertEquals("Save", prompter.asked.single().label)
        assertEquals(ActionRunCore.State.STOPPED, h.core.state)
        assertTrue(h.ui.events.last().startsWith("stopped:"))
    }
}
