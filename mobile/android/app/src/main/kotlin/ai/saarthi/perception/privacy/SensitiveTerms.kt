package ai.saarthi.perception.privacy

/**
 * Selective Cloud Vision — multilingual term tables for sensitive INTERACTIONS (not sensitive apps).
 *
 * A term alone never blocks a screen. [ScreenRiskClassifier] blocks only when a term meets an entry
 * affordance (an editable field, OTP digit boxes, a digit keypad, or a screen with no accessibility
 * tree), or when a payment-authorisation action is on screen. A term shown without an affordance
 * (an SMS that says "OTP", a Settings row "Screen lock: PIN") only marks that text line for redaction.
 *
 * Indic spellings: copied from SafetyConfigCache (NEEDS NATIVE REVIEW there too).
 */
object SensitiveTerms {

    enum class Category { PASSWORD, OTP, PIN, CARD_SECURITY, PAYMENT_CARD, GOV_ID, AUTH, PAYMENT_AUTH }

    private val TERMS: Map<Category, List<String>> = mapOf(
        Category.PASSWORD to listOf(
            "password", "passwd", "passphrase",
            "पासवर्ड", "கடவுச்சொல்",
            "ಪಾಸ್‌ವರ್ಡ್", "ಪಾಸ್ವರ್ಡ್", "ಗುಪ್ತಪದ",
            "పాస్‌వర్డ్", "పాస్వర్డ్",
            "പാസ്‌വേഡ്", "പാസ്വേഡ്", "പാസ്‌വേർഡ്", "രഹസ്യവാക്ക്",
        ),
        Category.OTP to listOf(
            "otp", "one time password", "one-time password", "one time code", "one-time code",
            "verification code", "security code sent", "enter code", "resend code", "6-digit code",
            "ओटीपी", "ಒಟಿಪಿ", "ಓಟಿಪಿ", "ఓటీపీ", "ఓటిపి", "ഒടിപി", "ഒ.ടി.പി",
        ),
        Category.PIN to listOf("pin", "mpin", "m-pin", "tpin", "upi pin", "atm pin", "passcode", "पिन"),
        Category.CARD_SECURITY to listOf("cvv", "cvc", "cvv2", "card security code", "card verification"),
        Category.PAYMENT_CARD to listOf("card number", "expiry date", "valid thru", "name on card"),
        Category.GOV_ID to listOf("aadhaar number", "aadhar number", "pan number", "आधार", "ஆதார்", "ಆಧಾರ್", "ఆధార్", "ആധാർ"),
        Category.AUTH to listOf(
            "sign in", "sign-in", "log in", "login", "log-in", "username", "user id", "user name",
            "customer id", "login id", "verify it's you", "verify it is you", "2-step verification",
            "two-step verification", "authenticate", "authentication",
        ),
    )

    /** Action labels that authorise money movement. Matched on actionable nodes (or OCR when no tree). */
    private val PAYMENT_AUTH_ACTIONS = listOf(
        "pay now", "pay securely", "proceed to pay", "confirm payment", "confirm and pay", "confirm & pay",
        "authorise payment", "authorize payment", "approve payment", "complete payment", "make payment",
        "confirm transaction", "authorise transaction", "authorize transaction", "slide to pay", "swipe to pay",
        "send money", "confirm transfer", "transfer now",
    )

    /** "Pay ₹499", "Pay Rs 20", "Pay $5": an amount-bearing pay button. */
    private val PAY_AMOUNT = Regex("""\bpay\s*(₹|rs\.?|inr|\$|€|£)\s*\d""", RegexOption.IGNORE_CASE)

    /** "pin" senses that are UI actions or address fields, never credentials. */
    private val PASSIVE_PIN = listOf(
        "pin chat", "pin message", "pin to top", "pinned", "unpin", "pin code", "pincode",
        "pin conversation", "pin app", "pin shortcut",
    )

    fun normalize(s: String): String = s.lowercase().replace(Regex("\\s+"), " ").trim()

    /** Categories whose terms occur in [text] (whole-word for ASCII terms; substring for Indic scripts). */
    fun categoriesIn(text: String?): Set<Category> {
        if (text.isNullOrBlank()) return emptySet()
        val t = normalize(text)
        val out = LinkedHashSet<Category>()
        for ((cat, terms) in TERMS) {
            if (terms.none { matches(t, it) }) continue
            if (cat == Category.PIN && isOnlyPassivePin(t)) continue
            out += cat
        }
        if (isPaymentAction(t)) out += Category.PAYMENT_AUTH
        return out
    }

    fun isPaymentAction(text: String?): Boolean {
        if (text.isNullOrBlank()) return false
        val t = normalize(text)
        return t == "pay" || PAYMENT_AUTH_ACTIONS.any { matches(t, it) } || PAY_AMOUNT.containsMatchIn(t)
    }

    /** One configured keyword in [text]: whole-word for ASCII, substring for Indic scripts. */
    fun containsTerm(text: String?, term: String): Boolean =
        !text.isNullOrBlank() && term.isNotBlank() && matches(normalize(text), term)

    private fun isOnlyPassivePin(t: String): Boolean =
        PASSIVE_PIN.any { it in t } && TERMS.getValue(Category.PIN).filter { it != "pin" }.none { matches(t, it) }

    private fun matches(lowerText: String, term: String): Boolean {
        val k = term.lowercase()
        val ascii = k.all { it.code < 128 }
        return if (ascii) Regex("""(?<![a-z0-9])${Regex.escape(k)}(?![a-z0-9])""").containsMatchIn(lowerText) else k in lowerText
    }
}
