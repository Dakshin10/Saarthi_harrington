package ai.saarthi.safety

import ai.saarthi.BuildConfig
import ai.saarthi.perception.privacy.ScreenRiskClassifier
import ai.saarthi.perception.privacy.SensitiveTerms
import ai.saarthi.screen.ScreenNormalizer
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger

/**
 * Financial apps (UPI, banks, ID wallets in [SafetyConfigCache.sensitivePackages]): migration from the
 * whole-app deny-list to per-screen classification (docs/decisions.md D17).
 *
 * Modes (Gradle property `saarthi.financialScreenPolicy`, default `shadow`):
 * - APP: every screen of a listed app is held (the legacy deny-list).
 * - SHADOW: same user-facing behaviour as APP; the screen-level verdict is also computed and only
 *   counted (reason codes, never screen text), so disagreements can be measured before switching.
 * - SCREEN: each screen is classified. A screen is held when any of these holds, else allowed:
 *   no readable accessibility tree (fail closed); a password field or password input type; any
 *   [ScreenRiskClassifier.liveBlockingReasons] (OTP/PIN boxes, keypad, credential inputs, payment
 *   authorisation); a credential term (password, OTP, PIN, CVV, card, government ID, login) anywhere
 *   in a short visible text, with or without an input; a configured keyword except the ones in
 *   [RELAXED_KEYWORDS]; an input whose purpose is unknown.
 *
 * Stricter than the generic classifier on purpose: inside a financial app, the words alone hold.
 * Only the bare word "UPI" is relaxed, because it is printed on every screen of a UPI app; the
 * UPI PIN screen is still held by the PIN terms and by the keypad rule.
 */
object FinancialScreenPolicy {

    enum class Mode {
        APP, SHADOW, SCREEN;

        companion object {
            fun parse(s: String?): Mode = when (s?.trim()?.lowercase()) {
                "app" -> APP
                "screen" -> SCREEN
                else -> SHADOW
            }
        }
    }

    /** Keywords not applied to plain screen text in SCREEN mode. See the class comment. */
    val RELAXED_KEYWORDS: Set<String> = setOf("upi", "यूपीआई", "யுபிஐ")

    private val HOLD_CATEGORIES = setOf(
        SensitiveTerms.Category.PASSWORD, SensitiveTerms.Category.OTP, SensitiveTerms.Category.PIN,
        SensitiveTerms.Category.CARD_SECURITY, SensitiveTerms.Category.PAYMENT_CARD,
        SensitiveTerms.Category.GOV_ID, SensitiveTerms.Category.AUTH, SensitiveTerms.Category.PAYMENT_AUTH,
    )

    @Volatile
    var mode: Mode = Mode.parse(BuildConfig.FINANCIAL_SCREEN_POLICY)

    private val shadow = ConcurrentHashMap<String, AtomicInteger>()

    /** True when a listed package is classified per screen (SCREEN mode) instead of held as an app. */
    fun defersToScreen(packageName: String?, denyPackages: Set<String> = SafetyConfigCache.sensitivePackages): Boolean =
        mode == Mode.SCREEN && packageName != null && packageName in denyPackages

    /** Screen-level verdict for a listed package. `isSensitive=true` holds the screen. */
    fun screenVerdict(
        nodes: List<ScreenNormalizer.RawNode>,
        keywords: Set<String> = SafetyConfigCache.sensitiveKeywords,
    ): SensitiveScreenDetector.DetectionResult {
        fun hold(r: String) = SensitiveScreenDetector.DetectionResult(true, r)
        if (!ScreenRiskClassifier.hasReadableTree(nodes)) return hold("unclassified_screen")
        val visible = nodes.filter { it.visible }
        if (visible.any { it.isPassword }) return hold("password_field")
        if (visible.any { SensitiveScreenDetector.isPasswordInputType(it.role, it.inputType) }) {
            return hold("numeric_password_input")
        }
        val blocking = ScreenRiskClassifier.liveBlockingReasons(nodes)
        if (blocking.isNotEmpty()) return hold("screen_" + blocking.first().name.lowercase())
        val texts = ScreenRiskClassifier.shortScreenTexts(nodes)
        if (texts.any { t -> SensitiveTerms.categoriesIn(t).any { it in HOLD_CATEGORIES } }) {
            return hold("credential_term")
        }
        val kws = keywords.filter { it.lowercase() !in RELAXED_KEYWORDS }
        if (texts.any { t -> kws.any { k -> SensitiveTerms.containsTerm(t, k) && !passivePin(t, k) } }) {
            return hold("sensitive_keyword")
        }
        if (ScreenRiskClassifier.hasUnclassifiedInput(nodes)) return hold("unclassified_input")
        return SensitiveScreenDetector.DetectionResult(false, null)
    }

    /** "Pin chat" style actions are not credentials (same rule as the generic detector). */
    private fun passivePin(text: String, keyword: String): Boolean =
        keyword.equals("pin", ignoreCase = true) && SensitiveTerms.categoriesIn(text).none { it == SensitiveTerms.Category.PIN }

    /** SHADOW mode: count what SCREEN mode would have decided. Reason codes only. */
    fun recordShadow(nodes: List<ScreenNormalizer.RawNode>) {
        if (nodes.isEmpty()) return
        val v = screenVerdict(nodes)
        val key = if (v.isSensitive) "would_hold_${v.reason}" else "would_allow"
        shadow.getOrPut(key) { AtomicInteger() }.incrementAndGet()
    }

    fun shadowCounts(): Map<String, Int> = shadow.mapValues { it.value.get() }

    fun resetShadowCounts() = shadow.clear()
}
