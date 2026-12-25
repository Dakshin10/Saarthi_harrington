package ai.saarthi.safety

import ai.saarthi.screen.ScreenNormalizer.RawNode
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** An offer that names UPI is not a payment page; everything that asks for a secret still is. */
class SensitiveOfferTest {
    private fun node(text: String, role: String = "text", password: Boolean = false) = RawNode(
        text = text, desc = null, viewId = null, role = role, boundsNorm = listOf(0.0, 0.1, 1.0, 0.2),
        clickable = false, checked = null, visible = true, isPassword = password,
    )

    private fun sensitive(vararg nodes: RawNode, pkg: String = "in.food") =
        SensitiveScreenDetector.evaluate(pkg, nodes.toList()).isSensitive

    @Test
    fun anOfferWithUpiDoesNotHoldThePage() {
        assertFalse(sensitive(node("₹50 off with UPI"), node("Search for biryani")))
        assertFalse(sensitive(node("Up to ₹75 cashback on UPI payments")))
        assertFalse(sensitive(node("₹200 OFF Paytm"), node("Hotpot 2 km")))
    }

    @Test
    fun aPageThatPaysOrAsksForASecretIsStillHeld() {
        val held = listOf(
            "Enter UPI PIN", "UPI ID", "Pay ₹499 with UPI and save ₹20", "Enter UPI ID to get 10% off",
            "₹50 off, enter your UPI PIN", "Your OTP is 4821", "Enter OTP", "Password",
        )
        for (text in held) assertTrue(text, sensitive(node(text)))
        assertTrue(sensitive(node("₹50 off with UPI", role = "edit_text")))
        assertTrue(sensitive(node("", password = true)))
    }

    @Test
    fun oneOfferDoesNotHideTheRealThingBesideIt() {
        assertTrue(sensitive(node("₹50 off with UPI"), node("Enter UPI PIN")))
    }

    @Test
    fun everyDeniedAppIsStillHeld() {
        for (pkg in SafetyConfigCache.sensitivePackages) {
            val result = SensitiveScreenDetector.evaluate(pkg, listOf(node("Home")))
            assertEquals(pkg, SensitiveScreenDetector.DetectionResult(true, "deny_package"), result)
        }
    }
}
