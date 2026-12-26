package ai.saarthi.action

import ai.saarthi.action.core.ActStep
import ai.saarthi.action.core.LocalActionSafety
import ai.saarthi.action.core.LocalActionSafety.Verdict
import ai.saarthi.action.core.StepAction
import ai.saarthi.action.core.ViewElement
import ai.saarthi.perception.privacy.PrivateValueDetector
import ai.saarthi.screen.AddressText
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** backend/tests/fixtures/address_cases.json on the phone. test_addresses.py reads it too. */
class SharedAddressCasesTest {
    private val cases: JSONObject = generateSequence(File("").absoluteFile) { it.parentFile }
        .map { File(it, "backend/tests/fixtures/address_cases.json") }.first { it.exists() }
        .let { JSONObject(it.readText()) }

    private fun strings(a: JSONArray) = (0 until a.length()).map(a::getString)

    private fun list(key: String) = strings(cases.getJSONArray(key))

    private fun rows(key: String) = cases.getJSONArray(key).let { all -> (0 until all.length()).map { strings(all.getJSONArray(it)) } }

    private fun tap(id: String, label: String, vararg page: ViewElement, guided: Boolean = false): Verdict =
        LocalActionSafety.check(ActStep(StepAction.TAP, elementId = id, label = label, risk = "none"), view("s", "in.food", *page), guided)

    @Test
    fun `addresses are hidden and other words are kept`() {
        for ((raw, shown) in rows("masked")) assertEquals(raw, shown, AddressText.mask(raw))
        for (raw in list("kept")) assertEquals(raw, AddressText.mask(raw))
        for ((raw, goal, shown) in rows("with_a_goal")) assertEquals(raw, shown, AddressText.mask(raw, goal))
    }

    @Test
    fun `the place of the phone is hidden wherever it stands`() {
        val pages = cases.getJSONArray("places_said_twice")
        for (i in 0 until pages.length()) {
            val texts = strings(pages.getJSONArray(i).getJSONArray(0))
            val places = AddressText.placesNamed(texts)
            val shown = texts.map { if (AddressText.isOneOf(it, places)) AddressText.HIDDEN else AddressText.mask(it) }
            assertEquals(strings(pages.getJSONArray(i).getJSONArray(1)), shown)
        }
    }

    @Test
    fun `an address in a picture is painted over`() {
        for ((raw, _) in rows("masked")) assertTrue(raw, PrivateValueDetector.isPrivate(raw))
        assertTrue(PrivateValueDetector.isPrivate("12 Example Street"))
        assertFalse(PrivateValueDetector.isPrivate("Select your address"))
    }

    @Test
    fun `pages that ask for an address are told from pages that show one`() {
        for (page in rows("choosers")) assertTrue(page.toString(), AddressText.isChooser(page))
        for (page in rows("not_choosers")) assertFalse(page.toString(), AddressText.isChooser(page))
    }

    @Test
    fun `a saved address is chosen only after a yes`() {
        val row = el("e1", null, row = 3)
        val page = arrayOf(
            el("e0", "Select a saved address", role = "text", row = 1), row,
            el("e2", "temp", role = "text", row = 3).copy(clickableAncestorId = "e1"),
            el("e3", "[address]", role = "text", row = 3).copy(clickableAncestorId = "e1"),
            el("e4", "Close", row = 6),
        )
        assertEquals(Verdict.Confirm("address_choice"), tap("e1", "temp", *page))
        assertEquals(Verdict.Confirm("address_choice"), tap("e2", "temp", *page))
        assertEquals(Verdict.Allow, tap("e4", "Close", *page))
    }

    @Test
    fun `buttons that choose an address need a yes`() {
        for (label in list("choosing_buttons")) assertTrue(label, tap("e0", label, el("e0", label, row = 0).copy(checked = false)) is Verdict.Confirm)
        val switch = el("e0", "Use device location", role = "switch", row = 0).copy(checked = false)
        assertEquals(Verdict.Allow, tap("e0", "Use device location", switch))
    }

    @Test
    fun `an address in a header is only shown`() {
        assertEquals(Verdict.Allow, tap("e0", "Home, [address]", el("e0", "Home, [address]", row = 0), el("e1", "Offers", row = 1)))
    }
}
