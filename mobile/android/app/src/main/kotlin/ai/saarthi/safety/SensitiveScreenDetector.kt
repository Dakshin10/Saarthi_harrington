package ai.saarthi.safety

import ai.saarthi.screen.ScreenNormalizer
import android.text.InputType

/**
 * Local-only sensitive-screen detector (never waits on the network).
 *
 * Phase 0 finding: Android AccessibilityService cannot read another window's FLAG_SECURE
 * via AccessibilityWindowInfo/AccessibilityNodeInfo; secure-window detection relies on
 * AccessibilityService.takeScreenshot() failure (ERROR_TAKE_SCREENSHOT_SECURE_WINDOW) in Phase 11.
 */
object SensitiveScreenDetector {

    data class DetectionResult(
        val isSensitive: Boolean,
        val reason: String? = null,
    )

    private val PASSWORD_INPUT_VARIATIONS = setOf(
        InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_VARIATION_PASSWORD,
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD,
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD,
        InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD,
    )

    fun isPasswordInputType(role: String, inputType: Int): Boolean {
        if (inputType == 0) return false
        val masked = inputType and (InputType.TYPE_MASK_CLASS or InputType.TYPE_MASK_VARIATION)
        if (masked in PASSWORD_INPUT_VARIATIONS) return true
        // Numeric password variation bit (0x10) on TYPE_CLASS_NUMBER (0x02)
        val isNumericPwd = (inputType and InputType.TYPE_MASK_CLASS) == InputType.TYPE_CLASS_NUMBER &&
            (inputType and InputType.TYPE_MASK_VARIATION) == InputType.TYPE_NUMBER_VARIATION_PASSWORD
        return role == "edit_text" && isNumericPwd
    }

    private val PASSIVE_CHAT_VIEW_ID_HINTS = listOf(
        "single_msg_tv",
        "conversations_row",
        "message_text",
        "chat_preview",
        "snippet",
    )

    private val PIN_SECURITY_CONTEXT = listOf(
        "enter",
        "upi",
        "atm",
        "passcode",
        "verify",
        "two-step",
        "lock",
        "security",
        "mpin",
        "tpin",
    )

    private fun isPassivePinAction(lowerText: String, role: String): Boolean {
        if (role == "edit_text") return false
        if (lowerText.contains("pin chat") ||
            lowerText.contains("pin message") ||
            lowerText.contains("pin to top") ||
            lowerText.contains("pinned") ||
            lowerText.contains("unpin")
        ) {
            return true
        }
        if (lowerText.trim() == "pin" || lowerText.contains("pin conversation")) {
            return true
        }
        return PIN_SECURITY_CONTEXT.none { ctx -> lowerText.contains(ctx) }
    }

    private val OFFER = Regex("""\b(off|offers?|cashback|save|savings?|discounts?|rewards?|coupons?|up\s?to)\b""")
    private val PAYS_OR_ASKS = Regex("""\bpay\b[\s:·|-]*(₹|rs\b|inr\b|\d)|\b(enter|verify|set|send|request|scan)\b""")

    /** The name of a way to pay, as beside a bank's logo: "UPI", "Paytm UPI", "UPI payments". */
    private val UPI_LOGO = Regex("""(?:(?:paytm|bhim|bank|hdfc|icici|sbi|axis|kotak|amazon pay|google pay|gpay|phonepe)\s+)*upi(?:\s+(?:payments?|accepted|available))?""")

    /** "₹50 off with UPI" is an advert. A field, a button that pays or a request for details is not. */
    private fun isUpiMention(lowerText: String, role: String): Boolean =
        role != "edit_text" && !PAYS_OR_ASKS.containsMatchIn(lowerText) &&
            (OFFER.containsMatchIn(lowerText) || UPI_LOGO.matches(lowerText.trim()))

    fun hasSensitiveKeyword(text: String, keywords: Set<String> = SafetyConfigCache.sensitiveKeywords): Boolean {
        if (text.isBlank()) return false
        val lower = text.lowercase()
        return keywords.any { kw ->
            val k = kw.lowercase()
            if (k.all { it.isLetter() && it.code < 128 }) {
                Regex("""\b${Regex.escape(k)}\b""").containsMatchIn(lower)
            } else {
                k in lower
            }
        }
    }

    fun evaluate(
        packageName: String,
        nodes: List<ScreenNormalizer.RawNode>,
        denyPackages: Set<String> = SafetyConfigCache.sensitivePackages,
        keywords: Set<String> = SafetyConfigCache.sensitiveKeywords,
    ): DetectionResult {
        if (packageName in denyPackages) {
            // D17 migration: the deny-list holds the whole app unless screen-level mode is on.
            // In screen-level mode an empty node list is unclassified and holds (fail closed).
            when (FinancialScreenPolicy.mode) {
                FinancialScreenPolicy.Mode.APP -> return DetectionResult(true, "deny_package")
                FinancialScreenPolicy.Mode.SHADOW -> {
                    FinancialScreenPolicy.recordShadow(nodes)
                    return DetectionResult(true, "deny_package")
                }
                FinancialScreenPolicy.Mode.SCREEN -> return FinancialScreenPolicy.screenVerdict(nodes, keywords)
            }
        }
        for (node in nodes) {
            if (node.isPassword) {
                return DetectionResult(true, "password_field")
            }
            if (isPasswordInputType(node.role, node.inputType)) {
                return DetectionResult(true, "numeric_password_input")
            }
            val viewIdLower = node.viewId.orEmpty().lowercase()
            if (node.role != "edit_text" &&
                PASSIVE_CHAT_VIEW_ID_HINTS.any { hint -> viewIdLower.contains(hint) }
            ) {
                continue
            }
            val combined = "${node.text.orEmpty()} ${node.desc.orEmpty()}"
            if (combined.isBlank()) continue
            val lower = combined.lowercase()
            val matchedKw = keywords.firstOrNull { kw ->
                val k = kw.lowercase()
                val hit = if (k.all { it.isLetter() && it.code < 128 }) {
                    Regex("""\b${Regex.escape(k)}\b""").containsMatchIn(lower)
                } else {
                    k in lower
                }
                if (!hit) {
                    false
                } else if (k == "pin") {
                    !isPassivePinAction(lower, node.role)
                } else if (k == "upi") {
                    !isUpiMention(lower, node.role)
                } else {
                    true
                }
            }
            if (matchedKw != null) {
                return DetectionResult(true, "sensitive_keyword")
            }
        }
        return DetectionResult(false, null)
    }

    fun localizedHaltSpeech(language: String): String = when (language.lowercase()) {
        "ta", "ta_mixed" -> "Idhu sensitive screen. Neenga dhaan details enter pannunga."
        "hi" -> "यह संवेदनशील स्क्रीन है। कृपया अपनी जानकारी खुद दर्ज करें।"
        "kn" -> "ಇದು ಸೂಕ್ಷ್ಮ ಪರದೆ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ವಿವರಗಳನ್ನು ನೀವೇ ತುಂಬಿರಿ."
        "te" -> "ఇది సున్నితమైన స్క్రీన్. దయచేసి మీ వివరాలను మీరే నమోదు చేయండి."
        "ml" -> "ഇത് സ്വകാര്യ സ്ക്രീൻ ആണ്. ദയവായി നിങ്ങളുടെ വിവരങ്ങൾ നിങ്ങൾ തന്നെ നൽകൂ."
        else -> "This is a sensitive screen. Please enter your details yourself."
    }

    fun localizedHaltCaption(language: String): String = when (language.lowercase()) {
        "ta", "ta_mixed" -> "நீங்களே விவரங்களை உள்ளிடவும்."
        "hi" -> "कृपया अपनी जानकारी खुद दर्ज करें।"
        "kn" -> "ದಯವಿಟ್ಟು ನಿಮ್ಮ ವಿವರಗಳನ್ನು ನೀವೇ ತುಂಬಿರಿ."
        "te" -> "దయచేసి మీ వివరాలను మీరే నమోదు చేయండి."
        "ml" -> "ദയവായി നിങ്ങളുടെ വിവരങ്ങൾ നിങ്ങൾ തന്നെ നൽകൂ."
        else -> "Please enter your details yourself."
    }
}
