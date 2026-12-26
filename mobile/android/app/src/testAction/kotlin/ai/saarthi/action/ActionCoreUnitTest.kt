package ai.saarthi.action

import ai.saarthi.action.control.ControlProtocol
import ai.saarthi.action.core.ActStep
import ai.saarthi.action.core.ActionCommandMapper
import ai.saarthi.action.core.ActionCommandMapper.Target
import ai.saarthi.action.core.ActionWire
import ai.saarthi.action.core.LocalActionSafety
import ai.saarthi.action.core.LocalActionSafety.Verdict
import ai.saarthi.action.core.Outcome
import ai.saarthi.action.core.SliderMove
import ai.saarthi.action.core.SnapshotFreshness
import ai.saarthi.action.core.StepAction
import ai.saarthi.action.core.TextFields
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SliderMoveTest {
    @Test
    fun oneMoveIsAFifthOfTheSliderAndStaysInside() {
        assertEquals(60f, SliderMove.target(0f, 100f, 40f, up = true)!!, 0.01f)
        assertEquals(20f, SliderMove.target(0f, 100f, 40f, up = false)!!, 0.01f)
        assertEquals(100f, SliderMove.target(0f, 100f, 95f, up = true)!!, 0.01f)
    }

    @Test
    fun aSliderAtItsEndOrWithoutARangeHasNowhereToGo() {
        assertNull(SliderMove.target(0f, 100f, 100f, up = true))
        assertNull(SliderMove.target(0f, 0f, 0f, up = true))
        assertNull(SliderMove.target(0f, 100f, Float.NaN, up = true))
    }

    @Test
    fun theHandleIsPressedWhereItStandsAndNeverOutsideTheSlider() {
        assertEquals(150f, SliderMove.handleX(100f, 200f, 0f, 10f, 5f), 0.01f)
        assertEquals(105f, SliderMove.handleX(100f, 200f, 0f, 10f, 0f), 0.01f)
        assertEquals(195f, SliderMove.handleX(100f, 200f, 0f, 10f, 10f), 0.01f)
    }

    @Test
    fun aBrightnessThatWasNotSavedDoesNotCount() {
        assertTrue(SliderMove.saved(before = 97, after = 148, up = true))
        assertFalse(SliderMove.saved(before = 97, after = 97, up = true))
        assertFalse(SliderMove.saved(before = 97, after = 148, up = false))
        assertFalse(SliderMove.saved(before = 97, after = null, up = true))
    }

    @Test
    fun aPageWithoutAFocusedFieldTakesOnlyPlainTextFromTheKeyboard() {
        assertTrue(TextFields.keyboardTakesText(0x4001)) // Samsung Notes
        assertTrue(TextFields.keyboardTakesText(0x20001)) // many lines
        for (secret in listOf(0x81, 0x91, 0xE1, 0x12)) assertFalse(TextFields.keyboardTakesText(secret))
        assertFalse(TextFields.keyboardTakesText(0)) // no text wanted
        assertFalse(TextFields.keyboardTakesText(2)) // a number: PINs look like this
        assertFalse(TextFields.keyboardTakesText(null))
    }

    @Test
    fun typedWordsCountOnlyWhenTheFieldShowsThem() {
        assertTrue(TextFields.shows("eggs, Buy milk", "buy milk"))
        assertTrue(TextFields.shows("98765 43210", "9876543210")) // the app may space a number
        assertTrue(TextFields.shows("\u0baa\u0bbe\u0bb2\u0bcd \u0bb5\u0bbe\u0b99\u0bcd\u0b95\u0bc1", "\u0baa\u0bbe\u0bb2\u0bcd"))
        assertFalse(TextFields.shows("buy", "buy milk"))
        assertFalse(TextFields.shows("", "buy milk"))
        assertFalse(TextFields.shows(null, "buy milk"))
        assertFalse(TextFields.shows("hello", "!!")) // signs are compared as they are
        assertTrue(TextFields.shows("hello!!", "!!"))
    }

    @Test
    fun onlyAChangeInTheAskedDirectionCounts() {
        assertTrue(SliderMove.moved(40f, 60f, up = true))
        assertFalse(SliderMove.moved(40f, 40f, up = true))
        assertFalse(SliderMove.moved(40f, 60f, up = false))
    }
}

class ActionCommandMapperTest {
    private val v = view(
        "s1", "com.android.settings",
        el("e0", "Display", role = "text", row = 0, clickable = false, ancestor = "e1"),
        el("e1", null, role = "link_or_row", row = 0),
        el("e2", "Search", role = "edit_text", row = 2),
        el("e3", "Password", role = "edit_text", row = 3),
    )

    @Test
    fun tapsTheCentreOfTheElementsNormalizedBounds() {
        val t = ActionCommandMapper.resolve(ActStep(StepAction.TAP, elementId = "e1"), v)
        assertEquals(Target.Tap(540f, 576f, "e1"), t)
    }

    @Test
    fun nonClickableTargetUsesItsClickableAncestor() {
        val t = ActionCommandMapper.resolve(ActStep(StepAction.TAP, elementId = "e0"), v) as Target.Tap
        assertEquals("e1", t.elementId)
    }

    @Test
    fun unknownIdsAndBadBoundsAreRejected() {
        assertTrue(ActionCommandMapper.resolve(ActStep(StepAction.TAP, elementId = "e9"), v) is Target.Reject)
        val bad = view("s2", "com.x", el("e0", "A").copy(boundsNorm = listOf(0.5f, 0.5f, 0.4f, 0.6f)))
        assertEquals(Target.Reject("bad_bounds"), ActionCommandMapper.resolve(ActStep(StepAction.TAP, elementId = "e0"), bad))
        val inBar = view("s3", "com.x", el("e0", "A").copy(boundsNorm = listOf(0.1f, 0.985f, 0.9f, 1f)))
        assertEquals(Target.Reject("bad_bounds"), ActionCommandMapper.resolve(ActStep(StepAction.TAP, elementId = "e0"), inBar))
    }

    @Test
    fun typingNeedsAnEditableField() {
        assertEquals(
            Target.Reject("not_a_text_field"),
            ActionCommandMapper.resolve(ActStep(StepAction.TYPE_TEXT, elementId = "e1", text = "hi"), v),
        )
        val t = ActionCommandMapper.resolve(ActStep(StepAction.TYPE_TEXT, elementId = "e2", text = "wifi"), v)
        assertTrue(t is Target.TypeInto)
    }

    @Test
    fun scrollIsAnEdgeSafeVerticalSwipe() {
        val t = ActionCommandMapper.resolve(ActStep(StepAction.SCROLL_DOWN), v) as Target.Swipe
        assertEquals(540f, t.x1)
        assertTrue(t.y1 > t.y2 && t.y2 >= 2400 * ActionCommandMapper.EDGE_TOP && t.y1 <= 2400 * (1 - ActionCommandMapper.EDGE_BOTTOM))
    }

    @Test
    fun onlyAllowListedIntentsAndPackages() {
        val bad = ActStep(StepAction.OPEN_INTENT, intent = JSONObject().put("kind", "UPI_PAY"))
        assertEquals(Target.Reject("intent_not_allowed"), ActionCommandMapper.resolve(bad, v))
        val call = ActStep(StepAction.OPEN_INTENT, intent = JSONObject().put("kind", "CALL"))
        assertEquals(Target.Reject("intent_not_allowed"), ActionCommandMapper.resolve(call, v))
        assertEquals(Target.Reject("deny_package"), ActionCommandMapper.resolve(ActStep(StepAction.OPEN_APP, packageName = "net.one97.paytm"), v))
        assertEquals(Target.OpenApp("com.whatsapp"), ActionCommandMapper.resolve(ActStep(StepAction.OPEN_APP, packageName = "com.whatsapp"), v))
    }

    @Test
    fun visionPointsAreValidatedOnThePhone() {
        assertEquals(Target.Tap(540f, 576f, null), ActionCommandMapper.resolveVisionPoint(0.5f, 0.24f, v))
        assertEquals(Target.Reject("secret_field"), ActionCommandMapper.resolveVisionPoint(0.5f, 0.54f, v))
        assertEquals(Target.Reject("point_outside_safe_area"), ActionCommandMapper.resolveVisionPoint(0.5f, 0.01f, v))
        assertEquals(Target.Reject("point_outside_safe_area"), ActionCommandMapper.resolveVisionPoint(1.2f, 0.5f, v))
        assertEquals(Target.Reject("bad_point"), ActionCommandMapper.resolveVisionPoint(Float.NaN, 0.5f, v))
        val sens = view("s4", "com.x", el("e0", "A"), sensitive = true)
        assertEquals(Target.Reject("sensitive_screen"), ActionCommandMapper.resolveVisionPoint(0.5f, 0.24f, sens))
        val pay = view("s5", "com.phonepe.app", el("e0", "A"))
        assertEquals(Target.Reject("deny_package"), ActionCommandMapper.resolveVisionPoint(0.5f, 0.24f, pay))
    }
}

class LocalActionSafetyTest {
    private val v = view(
        "s", "com.whatsapp",
        el("e0", "Send", row = 0),
        el("e1", "Voice call", row = 1),
        el("e2", "Password", role = "edit_text", row = 2),
        el("e3", "Pay now", row = 3),
        el("e4", "Chats", row = 4),
    )

    private fun check(action: StepAction, id: String?, text: String? = null, risk: String = "none") =
        LocalActionSafety.check(ActStep(action, elementId = id, text = text, risk = risk), v)

    @Test
    fun verdicts() {
        assertTrue(check(StepAction.TAP, "e0") is Verdict.Confirm)
        assertEquals(Verdict.Refuse("call_button"), check(StepAction.TAP, "e1"))
        assertEquals(Verdict.Refuse("secret_field"), check(StepAction.TYPE_TEXT, "e2", "1234"))
        assertEquals(Verdict.Refuse("banned_label"), check(StepAction.TAP, "e3"))
        assertEquals(Verdict.Allow, check(StepAction.TAP, "e4"))
        assertEquals(Verdict.Confirm("risk_high"), check(StepAction.TAP, "e4", risk = "high"))
        assertEquals(Verdict.Refuse("type_target_not_a_field"), check(StepAction.TYPE_TEXT, "e4", "hi"))
    }

    @Test
    fun sensitiveScreensAndDeniedAppsAreRefused() {
        val sens = view("s", "com.x", el("e0", "OK"), sensitive = true)
        assertTrue(LocalActionSafety.check(ActStep(StepAction.BACK), sens) is Verdict.Refuse)
        val own = view("s", "ai.saarthi.action", el("e0", "OK"))
        assertEquals(Verdict.Refuse("deny_package"), LocalActionSafety.check(ActStep(StepAction.TAP, elementId = "e0"), own))
        // Navigation away from a denied app stays allowed (it is how the run leaves it).
        assertEquals(Verdict.Allow, LocalActionSafety.check(ActStep(StepAction.HOME), own))
    }

    @Test
    fun indianLanguageLabels() {
        val ta = view("s", "com.whatsapp", el("e0", "அனுப்பு"), el("e1", "அழை", row = 1))
        assertTrue(LocalActionSafety.check(ActStep(StepAction.TAP, elementId = "e0"), ta) is Verdict.Confirm)
        assertEquals(Verdict.Refuse("call_button"), LocalActionSafety.check(ActStep(StepAction.TAP, elementId = "e1"), ta))
        val hi = view("s", "com.x", el("e0", "पैसे भेजें"))
        assertEquals(Verdict.Refuse("banned_label"), LocalActionSafety.check(ActStep(StepAction.TAP, elementId = "e0"), hi))
    }
}

class SnapshotFreshnessTest {
    private val planned = el("e2", "Attach", role = "image_button", row = 2)

    @Test
    fun sameIdSameLabel() {
        val fresh = view("f", "p", el("e0", "A"), el("e1", "B", row = 1), planned)
        assertEquals("e2", SnapshotFreshness.reidentify(planned, fresh)?.id)
    }

    @Test
    fun shiftedIdIsFoundByLabelAndRole() {
        val fresh = view("f", "p", el("e0", "Banner"), el("e1", "A", row = 1), el("e2", "B", row = 2), el("e3", "Attach", role = "image_button", row = 3))
        assertEquals("e3", SnapshotFreshness.reidentify(planned, fresh)?.id)
    }

    @Test
    fun goneOrAmbiguousIsNull() {
        assertNull(SnapshotFreshness.reidentify(planned, view("f", "p", el("e2", "Camera", role = "image_button"))))
        val twice = view("f", "p", el("e0", "Attach", role = "image_button"), el("e1", "Attach", role = "image_button", row = 1))
        assertNull(SnapshotFreshness.reidentify(planned, twice))
        val unlabeled = el("e0", null, role = "switch")
        assertNull(SnapshotFreshness.reidentify(unlabeled, view("f", "p", el("e1", null, role = "switch"))))
    }

    @Test
    fun theOnlyEmptyFieldIsFoundAgainAfterTheKeyboardMovedIt() {
        val note = el("e4", null, role = "edit_text")
        assertEquals("e3", SnapshotFreshness.reidentify(note, view("f", "p", el("e3", null, role = "edit_text", row = 2)))?.id)
        assertNull(SnapshotFreshness.reidentify(note, view("f", "p", el("e3", "a letter", role = "edit_text", row = 2))))
        val two = view("f", "p", el("e3", null, role = "edit_text", row = 2), el("e5", null, role = "edit_text", row = 3))
        assertNull(SnapshotFreshness.reidentify(note, two))
        val search = el("e3", null, role = "edit_text").copy(boundsNorm = listOf(0.2f, 0.05f, 0.7f, 0.09f))
        assertNull("a search box is not the note", SnapshotFreshness.reidentify(note, view("f", "p", search)))
    }

    /** Flipkart: the words in the search box change every few seconds, and "Mobiles" is a category too. */
    @Test
    fun aSearchBoxIsFoundByItsPlaceWhenItsHintChanges() {
        fun box(hint: String, top: Float = 0.18f) =
            el("e1", hint, role = "other").copy(boundsNorm = listOf(0.15f, top, 0.78f, top + 0.02f))
        val rest = arrayOf(
            el("e2", "Fashion", row = 3), el("e3", "Mobiles", role = "other", row = 4), el("e4", "Home", row = 5),
        )
        val before = view("a", "p", box("mobiles"), *rest)
        assertEquals("e1", SnapshotFreshness.reidentify(box("mobiles"), view("f", "p", box("laptops"), *rest), before)?.id)
        val otherPage = view("f", "p", box("laptops"), el("e2", "Pay", row = 3), el("e3", "Cart", row = 4), el("e4", "Back", row = 5))
        assertNull("another page", SnapshotFreshness.reidentify(box("mobiles"), otherPage, before))
        val row = box("Ravi").copy(inList = true)
        val people = view("a", "p", row, *rest)
        assertNull("a row of a list", SnapshotFreshness.reidentify(row, view("f", "p", box("Ramesh").copy(inList = true), *rest), people))
        val low = view("a", "p", box("Confirm", 0.9f), *rest)
        assertNull("a button at the bottom", SnapshotFreshness.reidentify(box("Confirm", 0.9f), view("f", "p", box("Pay", 0.9f), *rest), low))
    }

    /** Samsung Calendar: a popup came, ids shifted, and the unlabelled Save box was then Cancel. */
    @Test
    fun anUnlabelledElementIsOnlyTheSameWhereItWas() {
        val save = el("e5", null, role = "other", row = 2)
        assertEquals("e5", SnapshotFreshness.reidentify(save, view("f", "p", save))?.id)
        assertNull(SnapshotFreshness.reidentify(save, view("f", "p", el("e5", null, role = "other", row = 1))))
    }

    @Test
    fun anOldPlanFitsOnlyTheVerySameScreen() {
        val old = view("a", "p", el("e0", "Ravi", row = 1), at = 1_000)
        val now = view("b", "p", el("e0", "Ravi", row = 1), at = 9_000)
        assertTrue(SnapshotFreshness.sameScreen(old, now, 9_000))
        assertFalse(SnapshotFreshness.sameScreen(old, now.copy(packageName = "q"), 9_000))
        assertFalse(SnapshotFreshness.sameScreen(old, now.copy(sensitive = true), 9_000))
        assertFalse(SnapshotFreshness.sameScreen(old, view("b", "p", el("e0", "Ravi", row = 2)), 9_000))
        assertFalse(SnapshotFreshness.sameScreen(old, now, 31_001))
        assertFalse(SnapshotFreshness.sameScreen(old, now, 999))
    }

    @Test
    fun staleness() {
        val s = view("f", "p", at = 1_000)
        assertFalse(SnapshotFreshness.isStale(s, 5_000))
        assertTrue(SnapshotFreshness.isStale(s, 6_001))
        assertTrue(SnapshotFreshness.isStale(s, 999)) // a clock that went backwards is not trusted
    }
}

class ActionWireTest {
    private fun cmd(vararg steps: JSONObject, type: String = "action_step") = JSONObject()
        .put("type", type).put("run_id", "r").put("command_id", "r.c1").put("snapshot_id", "s")
        .put("rung", "tree").put("steps", JSONArray(steps.toList()))

    @Test
    fun parsesAChunk() {
        val c = ActionWire.parseCommand(
            cmd(JSONObject().put("action", "tap").put("element_id", "e1").put("label", "Wi-Fi"), JSONObject().put("action", "back")),
        )
        assertNotNull(c)
        assertEquals(2, c!!.steps.size)
        assertFalse(c.requiresConfirm)
        assertTrue(ActionWire.parseCommand(cmd(JSONObject().put("action", "tap").put("element_id", "e1"), type = "confirm_action"))!!.requiresConfirm)
    }

    @Test
    fun rejectsCoordinatesUnknownActionsAndLongChunks() {
        assertNull(ActionWire.parseCommand(cmd(JSONObject().put("action", "tap").put("x", 1).put("y", 2))))
        assertNull(ActionWire.parseCommand(cmd(JSONObject().put("action", "tap").put("bounds", JSONArray()))))
        assertNull(ActionWire.parseCommand(cmd(JSONObject().put("action", "pay"))))
        val four = Array(4) { JSONObject().put("action", "back") }
        assertNull(ActionWire.parseCommand(cmd(*four)))
        // A normalized point is only accepted on the vision rung.
        assertNull(ActionWire.parseCommand(cmd(JSONObject().put("action", "tap").put("point_norm", JSONArray(listOf(0.5, 0.5))))))
        assertNotNull(ActionWire.parseCommand(cmd(JSONObject().put("action", "vision_tap").put("point_norm", JSONArray(listOf(0.5, 0.5))))))
    }

    @Test
    fun snapshotJsonTellsWhatIsNotOnThePage() {
        val page = view("s", "com.x", el("e0", "A"))
        val whole = ActionWire.snapshotJson(page, canScrollDown = false)
        assertFalse(whole.getBoolean("truncated") || whole.getBoolean("can_scroll_down"))
        val part = ActionWire.snapshotJson(page.copy(truncated = true), canScrollDown = true)
        assertTrue(part.getBoolean("truncated") && part.getBoolean("can_scroll_down"))
    }

    @Test
    fun snapshotJsonTellsWhichControlsAreGreyedOut() {
        val page = view("s", "com.x", el("e0", "Next").copy(enabled = false), el("e1", "Back", row = 1))
        val sent = ActionWire.snapshotJson(page).getJSONArray("elements")
        assertTrue(sent.getJSONObject(0).getBoolean("disabled"))
        assertFalse(sent.getJSONObject(1).has("disabled"))
    }

    @Test
    fun snapshotJsonHasNoPixelBounds() {
        val json = ActionWire.snapshotJson(view("s", "com.x", el("e0", "A")))
        val e = json.getJSONArray("elements").getJSONObject(0)
        assertEquals(4, e.getJSONArray("bounds_norm").length())
        assertFalse(e.has("bounds"))
        assertEquals("top_center", e.getString("region"))
    }
}

class ControlProtocolTest {
    @Test
    fun validatesTheFixedCommandSet() {
        assertNull(ControlProtocol.validate(ControlProtocol.TAP, JSONObject().put("x", 10).put("y", 20)))
        assertEquals("bad_params", ControlProtocol.validate(ControlProtocol.TAP, JSONObject().put("x", -1).put("y", 20)))
        assertEquals("global_not_allowed", ControlProtocol.validate(ControlProtocol.GLOBAL, JSONObject().put("action", 4)))
        assertNull(ControlProtocol.validate(ControlProtocol.GLOBAL, JSONObject().put("action", 1)))
        assertEquals("key_not_allowed", ControlProtocol.validate(ControlProtocol.KEY, JSONObject().put("key_code", 26)))
        assertEquals("bad_duration", ControlProtocol.validate(
            ControlProtocol.SWIPE,
            JSONObject().put("startX", 1).put("startY", 1).put("endX", 2).put("endY", 2).put("duration", 0),
        ))
        assertEquals("unsupported_command", ControlProtocol.validate("shell", JSONObject().put("cmd", "rm -rf /")))
        assertEquals("bad_text", ControlProtocol.validate(ControlProtocol.INPUT, JSONObject().put("text", "")))
    }

    @Test
    fun strokePathEndsAtTheEndPointAndLifts() {
        val path = ControlProtocol.strokePath(0, 1000, 0, 200, 320)
        assertEquals(20, path.size)
        assertEquals(Triple(320L, 0f, 200f), path.last())
        assertTrue(path.zipWithNext().all { (a, b) -> b.first > a.first && b.third < a.third })
        assertEquals(1, ControlProtocol.strokePath(5, 5, 5, 5, 10).size)
    }

    @Test
    fun failureClassification() {
        val partial = ControlProtocol.Failure("partly", dispatched = true, recoverable = true)
        val refused = ControlProtocol.Failure("no", dispatched = false, recoverable = true)
        val fatal = ControlProtocol.Failure("pw", dispatched = false, recoverable = false)
        assertFalse(ControlProtocol.canRetryAfterReconnect(partial)) // never repeat input that may have landed
        assertTrue(ControlProtocol.canRetryAfterReconnect(refused))
        assertFalse(ControlProtocol.canRetryAfterReconnect(fatal))
        assertFalse(ControlProtocol.canRetryAfterReconnect(JSONException("bad")))
        assertFalse(ControlProtocol.shouldReleaseAutomation(IllegalArgumentException()))
        assertTrue(ControlProtocol.shouldReleaseAutomation(IllegalStateException()))
    }

    @Test
    fun repliesMapToOutcomes() {
        assertEquals(Outcome.DONE, ControlProtocol.outcomeOf(JSONObject().put("ok", true)))
        assertEquals(Outcome.UNKNOWN, ControlProtocol.outcomeOf(null))
        assertEquals(Outcome.UNKNOWN, ControlProtocol.outcomeOf(ControlProtocol.encodeFailure(ControlProtocol.Failure("x", dispatched = true))))
        assertEquals(Outcome.INVALID, ControlProtocol.outcomeOf(ControlProtocol.encodeFailure(IllegalArgumentException("unsupported"))))
        assertEquals(Outcome.REFUSED, ControlProtocol.outcomeOf(ControlProtocol.encodeFailure(ControlProtocol.Failure("pw", recoverable = false))))
        val long = ControlProtocol.encodeFailure(IllegalStateException("x".repeat(500)))
        assertEquals(300, long.getString("detail").length)
    }
}
