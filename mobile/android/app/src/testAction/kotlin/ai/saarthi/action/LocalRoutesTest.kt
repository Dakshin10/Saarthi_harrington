package ai.saarthi.action

import ai.saarthi.action.core.ActDone
import ai.saarthi.action.core.ActStep
import ai.saarthi.action.core.ActionWire
import ai.saarthi.action.core.LocalDecisionLink
import ai.saarthi.action.core.StepAction
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** One thing on a made-up page: rows as MIUI shows them, a control with its texts inside. */
private class Item(val role: String, val text: String?, val desc: String?, val clickable: Boolean, val list: Boolean, val box: List<Double>, val inside: Int? = null, val checked: Boolean? = null, val disabled: Boolean = false, val scrolls: Boolean = false)

private class Page(val app: String, val more: Boolean = false, val facts: Map<String, Any> = emptyMap()) {
    val items = mutableListOf<Item>()

    fun title(name: String) = apply {
        items += Item("image", null, "Back", true, false, listOf(.05, .05, .16, .1))
        items += Item("other", null, null, true, false, listOf(.07, .11, .6, .16))
        items += Item("text", name, null, false, false, listOf(.07, .11, .6, .16), items.lastIndex)
    }

    fun row(top: Double, vararg texts: String, switch: Boolean? = null, list: Boolean = true, disabled: Boolean = false) = apply {
        val box = listOf(0.0, top, 1.0, top + .07)
        items += Item("other", null, null, true, list, box, disabled = disabled)
        val row = items.lastIndex
        texts.forEach { items += Item("text", it, null, false, list, box, row) }
        if (switch != null) items += Item("checkbox", null, null, false, list, box, row, switch, disabled)
    }

    fun put(role: String, desc: String?, box: List<Double>, text: String? = null, clickable: Boolean = true, checked: Boolean? = null, list: Boolean = false, scrolls: Boolean = false) =
        apply { items += Item(role, text, desc, clickable, list, box, checked = checked, scrolls = scrolls) }

    fun json(id: String): JSONObject = JSONObject().put("snapshot_id", id).put("package", app).put("sensitive", false).put("can_scroll_down", more)
        .also { o -> facts.forEach { (k, v) -> o.put(k, v) } }
        .put("elements", JSONArray(items.mapIndexed { i, e ->
            JSONObject().put("id", "e$i").put("role", e.role).put("text", e.text ?: JSONObject.NULL).put("desc", e.desc ?: JSONObject.NULL)
                .put("clickable", e.clickable).put("visible", true).put("in_list", e.list).put("scrollable", e.scrolls)
                .put("clickable_ancestor_id", e.inside?.let { "e$it" } ?: JSONObject.NULL)
                .put("checked", e.checked ?: JSONObject.NULL).put("bounds_norm", JSONArray(e.box)).also { if (e.disabled) it.put("disabled", true) }
        }))
}

/** A phone that does what it is told, so that whole runs can be followed. */
class LocalRoutesTest {
    private val home = Page("com.example.launcher").put("other", "Phone", listOf(.1, .8, .3, .9))
    private var bluetooth = false
    private var dnd = false
    private var scale = 1.0
    private var chosen = "S"
    private var alarm: Triple<String, String, Boolean>? = null
    private var wheels = mutableListOf("AM", "12", "48")
    private var display = "7×8"
    private var keys = ""

    private fun bluetoothPage() = Page(SETTINGS, true, mapOf("bluetooth_on" to bluetooth)).title("Bluetooth")
        .row(.18, "Bluetooth", switch = bluetooth).row(.25, "Device name", "My phone")

    private fun soundPage() = Page(SETTINGS, true).title("Sound & vibration").row(.62, "Ringtone")
        .put("slider", "Media", listOf(.07, .56, .93, .59), clickable = false, list = true)
        .put("slider", "Ringtone", listOf(.07, .68, .93, .72), clickable = false, list = true)

    private fun soundBelow() = Page(SETTINGS, true, mapOf("dnd_on" to dnd)).title("Sound & vibration").row(.2, "Silent mode", switch = true)
        .row(.38, "Do not disturb", "There'll be no reminders", if (dnd) "On" else "Off")

    private fun dndPage() = Page(SETTINGS, facts = mapOf("dnd_on" to dnd)).title("Do not disturb").row(.18, "Do not disturb", switch = dnd, list = false)
        .row(.29, "When device is locked", switch = true, list = false)

    private fun displayPage() = Page(SETTINGS, true, mapOf("font_scale" to scale)).title("Display").row(.76, "Brightness level")

    private fun displayBelow() = Page(SETTINGS, facts = mapOf("font_scale" to scale)).title("Display").row(.36, "Font").row(.43, "Text size")

    private fun sizePage() = Page(SETTINGS, true, mapOf("font_scale" to scale)).title("Text size").also { p ->
        listOf("XXS", "XS", "S", "L", "XL").forEachIndexed { i, s -> p.put("button", s, listOf(.1 + i * .13, .86, .16 + i * .13, .89), checked = s == chosen, list = true) }
    }

    private fun brightnessPage() = Page(SETTINGS).title("Brightness level").row(.18, "Screen brightness", list = false)
        .put("slider", "Screen brightness", listOf(.07, .25, .93, .28), clickable = false).row(.36, "Automatic brightness", switch = false, list = false)

    private fun clockPage() = Page(CLOCK, true).title("Alarm").row(.37, "06:00", "pm", "Daily").put("checkbox", null, listOf(.8, .4, .93, .44), checked = true, list = true)
        .put("image_button", "Add alarm", listOf(.75, .77, .92, .86)).also { p ->
            alarm?.let { (time, half, on) -> p.row(.5, time, half, "Once").put("checkbox", null, listOf(.8, .52, .93, .56), checked = on, list = true) }
        }

    private fun pickerPage() = Page(CLOCK).put("button", "Cancel", listOf(.05, .11, .15, .15)).put("button", "Confirm", listOf(.86, .11, .96, .15)).also { p ->
        listOf(.05, .4, .73).forEachIndexed { i, x -> p.put("other", wheels[i], listOf(x, .21, x + .1, .45), scrolls = true) }
    }

    private fun calculatorPage() = Page(CALCULATOR).put("other", display.substringBefore("="), listOf(.06, .36, .94, .41)).also { p ->
        if ("=" in display) p.put("text", null, listOf(.5, .41, .94, .49), text = "= " + display.substringAfter("="))
        listOf("1", "2", "3", "4", "5", "0").forEachIndexed { i, d -> p.put("text", null, listOf(i * .1, .7, i * .1 + .1, .78), text = d) }
        listOf("clear", "multiply", "equals").forEachIndexed { i, d -> p.put("image", d, listOf(i * .1, .86, i * .1 + .1, .95)) }
    }

    private var now: () -> Page = { home }
    private var id = 0
    private val said = mutableListOf<String>()
    private val steps = mutableListOf<ActStep>()

    /** What the screen does on a press on [name]. */
    private fun press(name: String) {
        val screen = now()
        when {
            screen.app == CALCULATOR -> {
                if (name == "clear") { keys = ""; display = "" } else if (name == "equals") display = "$keys=" + keys.split("×").fold(1) { a, b -> a * b.toInt() }
                else { keys += if (name == "multiply") "×" else name; display = keys }
            }
            name == "Bluetooth" -> bluetooth = !bluetooth
            name == "Do not disturb" && screen.items.any { it.text == "Silent mode" } -> now = ::dndPage
            name == "Do not disturb" -> dnd = !dnd
            name == "Text size" -> now = ::sizePage
            name == "Brightness level" -> now = ::brightnessPage
            name in listOf("L", "XL") -> chosen = name
            name == "Add alarm" -> now = ::pickerPage
            name == "Confirm" -> { alarm = Triple("%02d:%s".format(wheels[1].toInt(), wheels[2]), wheels[0].lowercase(), true); now = ::clockPage }
            else -> error("pressed $name")
        }
    }

    private fun perform(step: ActStep, screen: Page) {
        val target = step.elementId?.let { screen.items[it.drop(1).toInt()] }
        when (step.action) {
            StepAction.TAP -> {
                assertTrue("a control is pressed", target!!.clickable)
                press(target.text ?: target.desc ?: screen.items.first { it.inside == screen.items.indexOf(target) && it.text != null }.text!!)
            }
            StepAction.SCROLL_DOWN -> now = if (screen.items.any { it.text == "Display" }) ::displayBelow else ::soundBelow
            StepAction.BACK -> { scale = 1.15; now = ::displayBelow }
            StepAction.WHEEL -> wheels[listOf(.05, .4, .73).indexOf(target!!.box[0])] = step.text!!
            StepAction.OPEN_APP -> now = if ("clock" in step.packageName!!) ::clockPage else ::calculatorPage
            StepAction.OPEN_INTENT -> when (val action = step.intent!!.optString("action")) {
                "android.settings.BLUETOOTH_SETTINGS" -> now = ::bluetoothPage
                "android.settings.ZEN_MODE_SETTINGS", "android.settings.SOUND_SETTINGS" -> now = ::soundPage
                "android.settings.DISPLAY_SETTINGS", "android.settings.TEXT_READING_SETTINGS" -> now = ::displayPage
                else -> if (step.intent!!.optString("kind") == "SET_ALARM") {
                    alarm = Triple("%02d:%02d".format(step.intent!!.getInt("hour"), step.intent!!.getInt("minutes")), "am", true)
                    now = ::clockPage
                } else error("opened $action")
            }
            else -> Unit
        }
    }

    /** Follows a run to its end. [before] may change the phone, or answer for a step instead of doing it. */
    private fun run(goal: String, guide: Boolean = true, language: String = "en", before: (ActStep) -> String? = { null }): ActDone {
        val replies = ArrayDeque<JSONObject>()
        val link = LocalDecisionLink.create(goal, language, guide) { replies += it }!!
        link.send(JSONObject().put("type", "action_start").put("screen", now().json("s${++id}")))
        repeat(80) {
            val message = replies.removeFirst()
            ActionWire.parseDone(message)?.let { return it }
            val command = ActionWire.parseCommand(message)!!
            if (command.speechText.isNotBlank()) said += command.speechText
            var miss: String? = null
            var executed = 0
            val planned = now() // the run core finds the planned control again by its name
            for (step in command.steps) {
                steps += step
                miss = before(step)
                if (miss != null) break
                perform(step, planned)
                executed++
            }
            link.send(
                JSONObject().put("type", "action_result").put("run_id", command.runId).put("command_id", command.commandId)
                    .put("executed", executed).put("outcome", if (miss == null) "DONE" else if (miss.startsWith("open_")) "REFUSED" else "INVALID")
                    .put("reason_code", miss ?: JSONObject.NULL).put("screen", now().json("s${++id}")),
            )
        }
        error("no end")
    }

    private fun taps() = steps.count { it.action == StepAction.TAP }

    @Test fun bluetoothPageOpensAndItsSwitchIsRinged() {
        val done = run("Turn on Bluetooth")
        assertEquals(listOf("Opening Bluetooth.", "Tap Bluetooth."), said)
        assertEquals("done", done.outcome)
        assertEquals("Bluetooth is on now.", done.speechText)
        assertEquals(listOf(StepAction.OPEN_INTENT, StepAction.TAP), steps.map { it.action })
    }

    @Test fun whatIsAlreadySoIsSaidAndNothingIsPressed() {
        bluetooth = true
        assertEquals("Bluetooth is already on.", run("turn on bluetooth", guide = false).speechText)
        assertEquals("ब्लूटूथ".isNotEmpty(), run("ब्लूटूथ चालू करो", language = "hi").speechText.contains("पहले से चालू"))
        assertEquals(0, taps())
        assertEquals("Bluetooth is off now.", run("turn off bluetooth", guide = false).speechText)
        assertEquals(1, taps())
    }

    @Test fun aSwitchThatDoesNotMoveIsNeverCalledDone() {
        val done = run("turn on bluetooth", guide = false) { if (it.action == StepAction.TAP) bluetooth = true; null }
        assertEquals("failed", done.outcome)
        assertEquals(1, taps())
    }

    @Test fun doNotDisturbBothWaysThroughMiuisSoundPage() {
        for (on in listOf(true, false)) for (guide in listOf(true, false)) {
            now = { home }
            dnd = !on
            steps.clear()
            assertEquals("Do not disturb is ${if (on) "on" else "off"} now.", run("turn ${if (on) "on" else "off"} do not disturb", guide).speechText)
            assertEquals(on, dnd)
            assertEquals(2, taps())
        }
    }

    @Test fun textSizeCountsOnlyWhenAndroidReportsIt() {
        val done = run("make the text bigger")
        assertEquals("The text is bigger now.", done.speechText)
        assertEquals("L", chosen)
        now = { home }; chosen = "XL"
        assertEquals("local_at_end", run("make the text bigger").reasonCode)
    }

    @Test fun brightnessAndRingVolumeMoveTheirOwnSlider() {
        assertEquals("The screen is brighter now.", run("make the screen brighter").speechText)
        assertTrue(said.last().startsWith("Slide Screen brightness"))
        now = { home }
        assertEquals("The ringing sound is louder now.", run("make the ringtone louder", guide = false).speechText)
        assertEquals(StepAction.SLIDER_UP, steps.last().action)
        now = { home }
        assertEquals("local_at_end", run("make the screen brighter") { if (it.action == StepAction.SLIDER_UP) "slider_at_end" else null }.reasonCode)
    }

    @Test fun alarmIsSetByTheWheelsAndProvenInTheList() {
        val done = run("set an alarm for 6:30 am")
        assertEquals("Your alarm for 6:30 am is on.", done.speechText)
        assertEquals(listOf("6", "30"), steps.filter { it.action == StepAction.WHEEL }.map { it.text })
        now = { home }; alarm = null
        assertEquals("done", run("set an alarm for 6 am", guide = false).outcome)
    }

    /** The list shows 06:00 pm. That is no alarm for 6 am. */
    @Test fun anotherHalfOfTheDayProvesNothing() {
        val done = run("set an alarm for 6 am", guide = false) { if (it.action == StepAction.OPEN_INTENT) { now = ::clockPage; steps += it }; if (it.action == StepAction.OPEN_INTENT) "open_x" else null }
        assertEquals("failed", done.outcome)
        now = ::clockPage
        assertEquals("done", run("set an alarm for 6 pm").outcome)
    }

    @Test fun sumIsPressedAndRead() {
        assertEquals("The answer is 100.", run("calculate 25 times 4").speechText)
        assertEquals(6, taps())
        now = { home }; steps.clear()
        assertEquals("The answer is 100.", run("what is 25 times 4", guide = false).speechText)
        assertEquals(6, taps())
    }

    @Test fun aWrongKeyStartsTheSumAgain() {
        var wrong = false
        val done = run("calculate 25 times 4") {
            if (it.label == "5" && !wrong) { wrong = true; press("3"); "user_tapped_other" } else null
        }
        assertEquals("The answer is 100.", done.speechText)
    }

    @Test fun aWrongTurnOpensTheRightPageAgain() {
        var lost = false
        val done = run("turn on bluetooth") {
            if (it.action == StepAction.TAP && !lost) { lost = true; now = { Page("com.example.other").row(.2, "Bluetooth") }; "user_tapped_other" } else null
        }
        assertEquals("Bluetooth is on now.", done.speechText)
        assertEquals("Let me open the right page again.", said[2])
    }

    @Test fun aStepThatNeverWorksEndsHonestly() {
        val done = run("turn on bluetooth") { if (it.action == StepAction.TAP) "target_not_found" else null }
        assertEquals("failed", done.outcome)
        assertFalse(bluetooth)
        now = { home }; steps.clear()
        assertEquals("failed", run("turn on bluetooth") { if (it.action == StepAction.TAP) "user_stuck" else null }.outcome)
        assertEquals(2, taps())
    }

    @Test fun aGreySwitchIsNotPressed() {
        now = { Page(SETTINGS).title("Battery saver").row(.18, "Use Battery Saver", switch = false, list = false, disabled = true) }
        assertEquals("local_locked", run("turn on battery saver", guide = false).reasonCode)
        assertEquals(0, taps())
    }

    @Test fun aMissingDetailIsAskedFor() {
        val done = run("set an alarm for 6", language = "ta")
        assertEquals("ask_user", done.outcome)
        assertEquals(listOf("காலை", "மாலை"), done.chips)
        assertTrue(steps.isEmpty())
    }

    private companion object {
        const val SETTINGS = "com.android.settings"
        const val CLOCK = "com.android.deskclock"
        const val CALCULATOR = "com.miui.calculator"
    }
}
