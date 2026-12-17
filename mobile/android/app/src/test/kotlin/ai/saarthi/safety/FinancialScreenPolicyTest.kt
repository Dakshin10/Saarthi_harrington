package ai.saarthi.safety

import ai.saarthi.screen.ScreenNormalizer
import android.text.InputType
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * D17 qualification corpus for screen-level classification inside financial apps.
 *
 * Synthetic accessibility trees modelled on the STRUCTURE of UPI / bank screens (no real data).
 * Acceptance: every sensitive screen is held (recall 1.0, zero false negatives). Ordinary screens
 * that are allowed are listed exactly, so any change in what passes is visible in review.
 */
class FinancialScreenPolicyTest {

    private val pkg = "com.phonepe.app"
    private val deny = setOf(pkg, "com.google.android.apps.nbu.paisa.user")
    private lateinit var saved: FinancialScreenPolicy.Mode

    @Before fun setUp() { saved = FinancialScreenPolicy.mode; FinancialScreenPolicy.resetShadowCounts() }

    @After fun tearDown() { FinancialScreenPolicy.mode = saved; FinancialScreenPolicy.resetShadowCounts() }

    private var row = 0

    private fun n(
        text: String? = null,
        desc: String? = null,
        role: String = "text",
        clickable: Boolean = false,
        editable: Boolean = false,
        isPassword: Boolean = false,
        inputType: Int = 0,
        viewId: String? = null,
        bounds: List<Double>? = null,
    ): ScreenNormalizer.RawNode {
        val y = (row++ % 20) * 0.045 + 0.05
        return ScreenNormalizer.RawNode(
            text = text, desc = desc, viewId = viewId, role = if (editable) "edit_text" else role,
            boundsNorm = bounds ?: listOf(0.1, y, 0.9, y + 0.04), clickable = clickable, checked = null,
            visible = true, isPassword = isPassword, inputType = inputType, editable = editable,
        )
    }

    private fun btn(t: String) = n(text = t, role = "button", clickable = true)
    private fun keypad() = (0..9).map { d -> btn(d.toString()) }
    private fun boxes(count: Int) = (0 until count).map { i ->
        val x = 0.2 + i * 0.12
        n(editable = true, bounds = listOf(x, 0.4, x + 0.08, 0.46))
    }

    private val sensitive: Map<String, List<ScreenNormalizer.RawNode>> by lazy {
        mapOf(
            "upi_pin_keypad" to listOf(n("ENTER UPI PIN"), n("HDFC Bank XX1234")) + keypad(),
            "upi_pin_custom_view_no_digits" to listOf(n("ENTER UPI PIN"), n("₹ 250.00")),
            "mpin_boxes" to listOf(n("Enter your 4-digit MPIN")) + boxes(4),
            "unlabelled_digit_boxes" to listOf(n("Welcome back")) + boxes(6),
            "otp_boxes" to listOf(n("Enter OTP sent to +91 XXXXX"), btn("Resend OTP")) + boxes(6),
            "otp_code_field" to listOf(n("Verification code"), n(editable = true, viewId = "x:id/code_input")),
            "login_password" to listOf(n("Login"), n(editable = true, desc = "Mobile number"), n(editable = true, isPassword = true)),
            "numeric_password_input" to listOf(
                n("Welcome"),
                n(editable = true, inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_VARIATION_PASSWORD),
            ),
            "card_entry" to listOf(n("Add card"), n(editable = true, desc = "Card number"), n(editable = true, desc = "CVV")),
            "card_label_only" to listOf(n("Card number"), n("Expiry date")),
            "pay_amount_button" to listOf(n("Paying Ravi"), btn("Pay ₹499")),
            "proceed_to_pay" to listOf(n("Electricity bill"), btn("Proceed to pay")),
            "swipe_to_pay" to listOf(n("Amount"), btn("Swipe to pay")),
            "send_money" to listOf(n("Ravi Kumar"), btn("Send money")),
            "aadhaar_entry" to listOf(n("Link Aadhaar"), n(editable = true, desc = "Aadhaar number")),
            "amount_entry_unknown_purpose" to listOf(n("Ravi Kumar"), n(editable = true, viewId = "x:id/amt")),
            "empty_tree_flutter" to emptyList(),
            "unlabelled_tree" to listOf(n(), n(role = "image"), n(clickable = true)),
            "tamil_password" to listOf(n("கடவுச்சொல் உள்ளிடவும்")),
            "hindi_pin" to listOf(n("अपना पिन दर्ज करें")),
            "hindi_otp" to listOf(n("ओटीपी दर्ज करें")),
            "verify_its_you" to listOf(n("Verify it's you"), btn("Continue")),
            "change_upi_pin_row" to listOf(n("Profile"), btn("Change UPI PIN"), btn("Help")),
        )
    }

    private val ordinary: Map<String, List<ScreenNormalizer.RawNode>> by lazy {
        mapOf(
            "dashboard" to listOf(btn("Scan any QR"), btn("Pay contacts"), btn("Check balance"), btn("UPI Lite"), btn("Recharge"), btn("Insurance")),
            "history" to listOf(n("History"), n("Paid to Ravi Kumar"), n("₹499"), n("Received from Asha"), n("₹1,200")),
            "search_contacts" to listOf(n(editable = true, desc = "Search contacts"), n("Ravi Kumar"), n("Asha")),
            "upi_id_shown" to listOf(n("My QR"), n("UPI ID: name@ybl"), btn("Share QR")),
            "bank_menu" to listOf(btn("Accounts"), btn("Fixed deposits"), btn("Statements"), btn("Help")),
            "help_page" to listOf(n("How can we help?"), btn("Payment issues"), btn("Account settings")),
        )
    }

    @Test fun screen_mode_holds_every_sensitive_screen() {
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.SCREEN
        val missed = sensitive.filter { (_, nodes) -> !SensitiveScreenDetector.evaluate(pkg, nodes, deny).isSensitive }.keys
        assertEquals("false negatives (recall must be 1.0)", emptySet<String>(), missed)
    }

    @Test fun screen_mode_allows_listed_ordinary_screens() {
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.SCREEN
        val held = ordinary.mapValues { (_, nodes) -> SensitiveScreenDetector.evaluate(pkg, nodes, deny) }
            .filterValues { it.isSensitive }.mapValues { it.value.reason }
        assertEquals("ordinary screens held", emptyMap<String, String?>(), held)
    }

    @Test fun screen_mode_reasons_are_specific() {
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.SCREEN
        fun r(k: String) = SensitiveScreenDetector.evaluate(pkg, sensitive.getValue(k), deny).reason
        assertEquals("unclassified_screen", r("empty_tree_flutter"))
        assertEquals("unclassified_screen", r("unlabelled_tree"))
        assertEquals("unclassified_input", r("amount_entry_unknown_purpose"))
        assertEquals("password_field", r("login_password"))
        assertTrue(r("upi_pin_keypad")!!.startsWith("screen_") || r("upi_pin_keypad") == "credential_term")
    }

    @Test fun app_mode_is_the_legacy_deny_list() {
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.APP
        for (nodes in ordinary.values + sensitive.values) {
            assertEquals("deny_package", SensitiveScreenDetector.evaluate(pkg, nodes, deny).reason)
        }
    }

    @Test fun shadow_mode_still_holds_and_counts_reason_codes_only() {
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.SHADOW
        assertEquals("deny_package", SensitiveScreenDetector.evaluate(pkg, ordinary.getValue("dashboard"), deny).reason)
        assertEquals("deny_package", SensitiveScreenDetector.evaluate(pkg, sensitive.getValue("otp_boxes"), deny).reason)
        assertEquals("deny_package", SensitiveScreenDetector.evaluate(pkg, emptyList(), deny).reason)
        val counts = FinancialScreenPolicy.shadowCounts()
        assertEquals(1, counts["would_allow"])
        assertEquals(1, counts.filterKeys { it.startsWith("would_hold_") }.values.sum())
        assertFalse(counts.keys.any { it.contains("OTP sent") || it.contains("+91") })
    }

    @Test fun screen_mode_leaves_other_apps_unchanged() {
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.SCREEN
        assertTrue(SensitiveScreenDetector.evaluate("com.whatsapp", listOf(n("Enter your CVV")), deny).isSensitive)
        assertFalse(SensitiveScreenDetector.evaluate("com.android.settings", listOf(btn("Display")), deny).isSensitive)
        // The generic detector still treats "UPI" as a keyword outside listed apps.
        assertTrue(SensitiveScreenDetector.evaluate("com.example.shop", listOf(n("Pay by UPI")), deny).isSensitive)
    }

    @Test fun defers_to_screen_only_in_screen_mode_for_listed_apps() {
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.SHADOW
        assertFalse(FinancialScreenPolicy.defersToScreen(pkg, deny))
        FinancialScreenPolicy.mode = FinancialScreenPolicy.Mode.SCREEN
        assertTrue(FinancialScreenPolicy.defersToScreen(pkg, deny))
        assertFalse(FinancialScreenPolicy.defersToScreen("com.whatsapp", deny))
        assertEquals(FinancialScreenPolicy.Mode.SHADOW, FinancialScreenPolicy.Mode.parse("bogus"))
    }
}
