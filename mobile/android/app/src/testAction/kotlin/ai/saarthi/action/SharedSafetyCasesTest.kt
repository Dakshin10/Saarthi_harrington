package ai.saarthi.action

import ai.saarthi.action.core.ActStep
import ai.saarthi.action.core.LocalActionSafety
import ai.saarthi.action.core.LocalActionSafety.Verdict
import ai.saarthi.action.core.StepAction
import ai.saarthi.safety.SensitiveScreenDetector
import ai.saarthi.screen.Redactor
import ai.saarthi.screen.ScreenNormalizer.RawNode
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** backend/tests/fixtures/safety_cases.json on the phone. test_shared_safety_cases.py reads it too. */
class SharedSafetyCasesTest {
    private val cases: JSONObject = generateSequence(File("").absoluteFile) { it.parentFile }
        .map { File(it, "backend/tests/fixtures/safety_cases.json") }.first { it.exists() }
        .let { JSONObject(it.readText()) }

    private fun list(key: String) = strings(cases.getJSONArray(key))

    private fun pages(key: String) = cases.getJSONArray(key).let { all -> (0 until all.length()).map { strings(all.getJSONArray(it)) } }

    private fun strings(a: JSONArray) = (0 until a.length()).map(a::getString)

    private fun tap(label: String, page: List<String> = emptyList(), guided: Boolean = false): Verdict {
        val texts = page.mapIndexed { i, t -> el("e${i + 1}", t, role = "text", row = i + 1) }
        val screen = view("s", "in.ride", el("e0", label, role = "button", row = 0), *texts.toTypedArray())
        return LocalActionSafety.check(ActStep(StepAction.TAP, elementId = "e0", label = label, risk = "none"), screen, guided)
    }

    private fun held(labels: List<String>, role: String = "text", pkg: String = "in.food") = SensitiveScreenDetector.evaluate(
        pkg,
        labels.map {
            RawNode(
                text = it, desc = null, viewId = null, role = role, boundsNorm = listOf(0.0, 0.1, 1.0, 0.2),
                clickable = false, checked = null, visible = true,
            )
        },
    ).isSensitive

    @Test
    fun aFinalButtonIsNeverPressedAndGuideWarns() {
        for (label in list("final")) {
            assertEquals(label, Verdict.Refuse("final_button"), tap(label))
            assertEquals(label, Verdict.Confirm("final_button"), tap(label, guided = true))
        }
    }

    @Test
    fun besideAPriceMoreButtonsAreFinal() {
        for (label in list("final_beside_a_price")) for (page in pages("price_pages")) {
            val verdict = tap(label, page)
            assertEquals("$label $page", Verdict.Refuse("final_button"), verdict)
        }
    }

    @Test
    fun ordinaryButtonsStayAllowed() {
        for (label in list("never_final")) {
            assertEquals(label, Verdict.Allow, tap(label))
            assertEquals(label, Verdict.Allow, tap(label, listOf("Total ₹499")))
        }
    }

    @Test
    fun aButtonThatPaysIsRefused() {
        for (label in list("banned")) assertEquals(label, Verdict.Refuse("banned_label"), tap(label))
    }

    @Test
    fun aPriceAnOfferOrALogoHoldsNothing() {
        for (page in pages("pages_open")) assertFalse("$page", held(page))
    }

    @Test
    fun aPageThatAsksForASecretIsHeld() {
        for (page in pages("pages_held")) assertTrue("$page", held(page))
        for (label in list("fields_held")) assertTrue(label, held(listOf(label), role = "edit_text"))
    }

    @Test
    fun everyDeniedAppIsHeldAndNeverTouched() {
        for (pkg in list("denied_packages")) {
            assertTrue(pkg, held(listOf("Home"), pkg = pkg))
            assertTrue(pkg, LocalActionSafety.isDeniedPackage(pkg))
        }
    }

    private fun pairs(key: String) = pages(key).map { it[0] to it[1] }

    private fun tapIn(pkg: String, label: String): Verdict = LocalActionSafety.check(
        ActStep(StepAction.TAP, elementId = "e0", label = label, risk = "none"), view("s", pkg, el("e0", label)),
    )

    @Test
    fun aButtonThatGivesSomethingAwayIsAskedAbout() {
        for ((pkg, label) in pairs("asks_first")) assertTrue("$pkg $label", tapIn(pkg, label) is Verdict.Confirm)
        for ((pkg, label) in pairs("asks_nothing")) assertEquals("$pkg $label", Verdict.Allow, tapIn(pkg, label))
    }

    @Test
    fun onlyTheUserAnswersAndroidsOwnQuestions() {
        assertEquals(list("system_prompts").toSet(), LocalActionSafety.SYSTEM_PROMPT_PACKAGES)
        for (pkg in list("system_prompts")) assertTrue(pkg, tapIn(pkg, "While using the app") is Verdict.Refuse)
    }

    @Test
    fun everySaarthiBuildIsLeftAlone() {
        for (pkg in listOf("ai.saarthi", "ai.saarthi.action", "ai.saarthi.action.dev")) assertTrue(pkg, LocalActionSafety.isDeniedPackage(pkg))
        assertFalse(LocalActionSafety.isDeniedPackage("ai.saarthix.other"))
    }

    @Test
    fun aPhoneNumberIsMaskedHoweverItIsWritten() {
        for ((shown, masked) in pairs("private_masked")) assertEquals(masked, Redactor.redactText(shown))
        for (shown in list("private_kept")) assertEquals(shown, Redactor.redactText(shown))
    }
}
