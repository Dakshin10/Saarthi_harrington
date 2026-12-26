package ai.saarthi.perception.privacy

import ai.saarthi.screen.AddressText

/**
 * Selective Cloud Vision — finds private VALUES in on-device OCR text (never sent anywhere).
 *
 * A hit means "solid-fill this text line before upload". A hit never blocks the screen: an email,
 * phone number or balance on an ordinary screen is redacted, and the rest of the screen is kept.
 * Over-redaction is the safe failure (a year such as "2024" is a 4-digit run and is filled too).
 */
object PrivateValueDetector {

    enum class Kind { EMAIL_OR_UPI_ID, DIGIT_RUN, MASKED_NUMBER, AMOUNT, PAN, IFSC, ADDRESS, SENSITIVE_TERM }

    private val EMAIL = Regex("""[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+""")
    /** 4+ digits, allowing single spaces or dashes between them (phones, accounts, cards, OTPs, Aadhaar). */
    private val DIGIT_RUN = Regex("""\d(?:[ \-]?\d){3,}""")
    private val MASKED = Regex("""[xX*•●·]{2,}[ \-]?\d{2,}""")
    private val AMOUNT = Regex(
        """(₹|\brs\.?|\binr\b|\$|€|£)\s?\d|\b\d{1,3}(,\d{2,3})+(\.\d{1,2})?\b|\b\d+\.\d{2}\b""",
        RegexOption.IGNORE_CASE,
    )
    private val PAN = Regex("""\b[A-Z]{5}\d{4}[A-Z]\b""")
    private val IFSC = Regex("""\b[A-Z]{4}0[A-Z0-9]{6}\b""")

    /** Words that label a private value next to it ("Balance", "A/c no."): fill the whole line. */
    private val VALUE_LABELS = listOf(
        "balance", "account number", "account no", "a/c", "acct", "upi id", "vpa", "ifsc", "card ending",
        "available limit", "credit limit", "date of birth", "dob",
    )

    fun kindsIn(text: String?): Set<Kind> {
        if (text.isNullOrBlank()) return emptySet()
        val out = LinkedHashSet<Kind>()
        if (EMAIL.containsMatchIn(text)) out += Kind.EMAIL_OR_UPI_ID
        if (DIGIT_RUN.containsMatchIn(text)) out += Kind.DIGIT_RUN
        if (MASKED.containsMatchIn(text)) out += Kind.MASKED_NUMBER
        if (AMOUNT.containsMatchIn(text)) out += Kind.AMOUNT
        if (PAN.containsMatchIn(text)) out += Kind.PAN
        if (IFSC.containsMatchIn(text)) out += Kind.IFSC
        if (AddressText.isAddressLine(text)) out += Kind.ADDRESS
        val lower = SensitiveTerms.normalize(text)
        val sensitiveCategory = SensitiveTerms.categoriesIn(text).any { it != SensitiveTerms.Category.AUTH }
        if (sensitiveCategory || VALUE_LABELS.any { it in lower }) out += Kind.SENSITIVE_TERM
        return out
    }

    fun isPrivate(text: String?): Boolean = kindsIn(text).isNotEmpty()
}
