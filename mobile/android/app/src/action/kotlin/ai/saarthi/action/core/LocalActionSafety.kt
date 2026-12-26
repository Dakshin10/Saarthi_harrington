package ai.saarthi.action.core

import ai.saarthi.OwnPackage
import ai.saarthi.screen.AddressText

/**
 * Phone-side veto for action mode. The backend's safety node checks every step first; this is the
 * second, independent check (docs/ACTION_MODE_PLAN.md 1.6). Fails closed: anything it cannot
 * read is refused.
 */
object LocalActionSafety {
    /** Never act inside these apps (mirrors backend app/safety/policy.py plus Saarthi itself). */
    val DENY_PACKAGES: Set<String> = setOf(
        "com.phonepe.app",
        "net.one97.paytm",
        "in.org.npci.upiapp",
        "com.google.android.apps.nbu.paisa.user",
        "com.amazon.mShop.android.shopping",
        "com.sbi.lotusintouch",
        "com.snapwork.hdfc",
        "com.csam.icici.bank.imobile",
        "com.axis.mobile",
        "com.msf.kbank.mobile",
        "in.gov.uidai.mAadhaarPlus",
        "com.digilocker.android",
        // Remote-access apps: a common scam vector.
        "com.anydesk.anydeskandroid",
        "com.teamviewer.teamviewer.market.mobile",
        "com.teamviewer.quicksupport.market",
        "com.rustdesk.rustdesk",
        "com.sand.airdroid",
        // Saarthi itself, permission prompts and installers.
        "ai.saarthi",
        "ai.saarthi.action",
    )

    /** Android's own questions ("Allow Rapido to use this device's location?"): only the user answers them. */
    val SYSTEM_PROMPT_PACKAGES: Set<String> = setOf(
        "com.android.permissioncontroller",
        "com.google.android.permissioncontroller",
        "com.android.packageinstaller",
        "com.google.android.packageinstaller",
    )

    /**
     * Google's dialogs over any app ("For a better experience, turn on device location"): a tap may
     * switch something on or share something, whatever its button is called. Mirrors policy.py.
     */
    private val CONSENT_PACKAGES = setOf("com.google.android.gms")
    private val DECLINES = Regex(
        """^\W*(?:no|no,? thanks?(?: you)?|not now|cancel|close|dismiss|skip|later|maybe later|deny|back|navigate up|never)\W*$""",
        RegexOption.IGNORE_CASE,
    )
    private val GRANTS = Regex(
        """^\W*(?:(?:yes|ok|okay)\W+)?(?:i\s+)?(?:turn on|switch on|enable|activate|agree|accept|grant)\b""",
        RegexOption.IGNORE_CASE,
    )
    private val GRANT_LABELS = setOf("சம்மதம்", "ஏற்கிறேன்", "सहमत", "स्वीकार करें", "चालू करें")
    private const val MAX_BUTTON_WORDS = 5
    private const val SETTINGS = "com.android.settings"

    /** Would a tap on this agree to, or switch on, something? In Settings the user asked for the switch itself. */
    fun grantsSomething(label: String?, packageName: String): Boolean {
        val name = label.orEmpty().trim()
        if (packageName in CONSENT_PACKAGES) return !DECLINES.matches(name)
        if (packageName == SETTINGS || name.split(Regex("\\s+")).size > MAX_BUTTON_WORDS) return false
        return GRANTS.containsMatchIn(name) || name in GRANT_LABELS
    }

    /** Labels that are never tapped in action mode, confirmed or not. */
    private val BANNED_LABELS = listOf(
        "pay", "pay now", "confirm payment", "send money", "upi pin", "transfer", "add money",
        "delete account", "remove account", "close account", "factory reset", "erase all data",
        "reset phone", "reset device", "otp", "one time password", "cvv", "enter pin", "mpin",
        "பணம் அனுப்பு", "கணக்கை நீக்கு",
        "भुगतान", "पैसे भेजें", "खाता हटाएँ", "फ़ैक्टरी रीसेट", "ओटीपी",
    )

    /** Calls stop at the dialer: Saarthi never presses a call button. */
    private val CALL_LABELS = listOf(
        "call", "voice call", "video call", "dial", "place call", "start call",
        "அழை", "அழைப்பு", "कॉल", "कॉल करें",
    )

    /** Fields Saarthi never types into or taps to focus. */
    private val SECRET_FIELD_TERMS = listOf(
        "password", "passcode", "pin", "otp", "one time password", "verification code", "cvv",
        "card number", "upi", "aadhaar", "aadhar", "mpin",
        "கடவுச்சொல்", "பின்", "पासवर्ड", "पिन", "ओटीपी", "आधार", "यूपीआई",
    )

    /** Labels that need a spoken + on-card confirmation before the step runs. */
    private val CONFIRM_LABELS = listOf(
        "send", "delete", "remove", "install", "uninstall", "update", "save",
        "post", "share", "submit", "block", "report", "screen lock", "lock screen",
        "fingerprint", "password", "security", "sign out", "log out", "logout", "allow",
        "turn off", "disable", "confirm",
        "அனுப்பு", "நீக்கு", "சேமி",
        "भेजें", "हटाएँ", "सहेजें",
    )

    /**
     * The button that books or orders (mirrors backend FINAL_BUTTON). Action never presses it, not
     * even after a "yes"; in Guide the user presses it, after a warning.
     */
    private val FINAL_BUTTON = Regex(
        """^\W*(?:the\s+)?(?:book|request)(?:\s+button)?\W*$""" +
            """|\bcheck\s?out\b|\bsubscribe\b""" +
            """|\b(?:make|continue to|proceed to|go to)\s+(?:the\s+)?payment\b""" +
            """|\bbook\s+(?:\w+\s+){0,2}(?:bike|auto|cab|car|ride|taxi|parcel|tickets?|seats?|room|table)\b""" +
            """|\brequest\s+(?:\w+\s+){0,2}(?:ride|bike|auto|cab|car|taxi|trip|uber\w*)\b""" +
            """|\bconfirm\s+(?:(?:and|&|your|my|the)\s+)*(?:book\w*|orders?|ride|trip|request|purchase|uber\w*)\b""" +
            """|\bplace\s+(?:\w+\s+)?order\b|\b(?:book|order|buy|request|recharge) now\b""" +
            """|\bproceed to (?:book|buy|order)\b|\bstart\s+(?:\w+\s+){0,3}trial\b""" +
            """|\b(?:slide|swipe) to (?:book|order|confirm|request)\b|\btap to (?:book|order)\b""" +
            """|बुक करें|ऑर्डर करें|புக் செய்|ஆர்டர் செய்""",
        RegexOption.IGNORE_CASE,
    )

    /** Beside a price, a button that starts like this is the last one, whatever follows ("Confirm Bolt"). */
    private val PRICE = Regex("""[₹$€£]\s*\d|\b(?:rs|inr)\b\.?\s*\d""", RegexOption.IGNORE_CASE)
    private val FINAL_BESIDE_A_PRICE =
        Regex(
            """^\W*(?:book|request|confirm|order|buy|pay|recharge|check\s?out|subscribe)\b""" +
                """|^\W*choose\s+(?:\w+\s+){0,2}(?:uber\w*|bike|auto|cab|car|ride|taxi|moto|go|premier|xl)\b""",
            RegexOption.IGNORE_CASE,
        )

    fun showsPrice(view: SnapshotView): Boolean =
        PRICE.containsMatchIn(view.elements.joinToString(" ") { listOfNotNull(it.text, it.desc).joinToString(" ") })

    fun isFinalButton(label: String?, besideAPrice: Boolean = false): Boolean =
        label != null && (FINAL_BUTTON.containsMatchIn(label) || (besideAPrice && FINAL_BESIDE_A_PRICE.containsMatchIn(label)))

    sealed class Verdict {
        data object Allow : Verdict()
        data class Confirm(val reason: String) : Verdict()
        data class Refuse(val reason: String) : Verdict()
    }

    fun isDeniedPackage(pkg: String?): Boolean =
        pkg.isNullOrBlank() || pkg in DENY_PACKAGES || pkg in SYSTEM_PROMPT_PACKAGES || OwnPackage.isOwn(pkg)

    private fun containsTerm(text: String, term: String): Boolean {
        val t = text.lowercase()
        if (term.all { it.code < 128 }) {
            return Regex("\\b${Regex.escape(term)}\\b").containsMatchIn(t)
        }
        return term in t
    }

    fun labelBanned(label: String?): String? =
        label?.let { l -> BANNED_LABELS.firstOrNull { containsTerm(l, it) } }

    fun labelNeedsConfirm(label: String?): String? =
        label?.let { l -> CONFIRM_LABELS.firstOrNull { containsTerm(l, it) } }

    fun isCallLabel(label: String?): Boolean =
        label != null && CALL_LABELS.any { containsTerm(label, it) }

    fun isSecretField(label: String?): Boolean =
        label != null && SECRET_FIELD_TERMS.any { containsTerm(label, it) }

    private val SWITCHES = setOf("switch", "checkbox") // "Use location" in the Settings
    private const val LARGEST_ROW = 0.25f // share of the screen height: anything taller is a page

    /** Would this step choose, change or confirm where something is delivered? Mirrors addresses.py. */
    fun choosesAddress(step: ActStep, view: SnapshotView): Boolean {
        val target = view.element(step.elementId)
        val names = listOfNotNull(step.label, target?.text, target?.desc).filter { it.isNotBlank() }
        val page = view.elements.filter { it.visible }.flatMap { listOfNotNull(it.text, it.desc) }
        if (AddressText.isTrip(page)) return false
        if (target?.role !in SWITCHES && names.any(AddressText::isChoosingLabel)) return true
        if (target == null || !AddressText.isChooser(page)) return false
        val row = target.clickableAncestorId ?: target.id
        val isRow = target.boundsNorm[3] - target.boundsNorm[1] < LARGEST_ROW
        val inRow = view.elements.filter {
            it.id == row || it.clickableAncestorId == row || (isRow && isInside(it.boundsNorm, target.boundsNorm))
        }.flatMap { listOfNotNull(it.text, it.desc) }
        return (names + inRow).any(AddressText::looksLikeAddress)
    }

    private fun isInside(inner: List<Float>, outer: List<Float>): Boolean {
        val x = (inner[0] + inner[2]) / 2
        val y = (inner[1] + inner[3]) / 2
        return x in outer[0]..outer[2] && y in outer[1]..outer[3]
    }

    /** Verdict for one step on the snapshot it was planned on. */
    fun check(step: ActStep, view: SnapshotView, guided: Boolean = false): Verdict {
        if (view.sensitive) return Verdict.Refuse("sensitive_screen:${view.sensitiveReason ?: "unknown"}")
        if (step.action != StepAction.HOME && step.action != StepAction.BACK && step.action != StepAction.WAIT &&
            step.action != StepAction.OPEN_APP && step.action != StepAction.OPEN_INTENT &&
            isDeniedPackage(view.packageName)
        ) {
            return Verdict.Refuse("deny_package")
        }
        if (step.action == StepAction.OPEN_APP && isDeniedPackage(step.packageName)) {
            return Verdict.Refuse("deny_package")
        }
        val el = view.element(step.elementId)
        val label = listOfNotNull(el?.label, step.label).joinToString(" ").ifBlank { null }
        labelBanned(label)?.let { return Verdict.Refuse("banned_label") }
        if (step.action == StepAction.TYPE_TEXT) {
            if (el == null || !el.isEditable) return Verdict.Refuse("type_target_not_a_field")
            if (isSecretField(label)) return Verdict.Refuse("secret_field")
            labelBanned(step.text)?.let { return Verdict.Refuse("banned_text") }
        }
        val touches = step.action == StepAction.TAP || step.action == StepAction.LONG_PRESS ||
            step.action == StepAction.VISION_TAP || step.action == StepAction.SLIDER_UP || step.action == StepAction.SLIDER_DOWN
        if (touches) {
            if (el?.isEditable == true && isSecretField(label)) return Verdict.Refuse("secret_field")
            if (isCallLabel(label)) return Verdict.Refuse("call_button")
            // Each name by itself: some rules look at how the name begins.
            val besideAPrice = showsPrice(view)
            if (listOf(el?.text, el?.desc, step.label).any { isFinalButton(it, besideAPrice) }) {
                return if (guided) Verdict.Confirm("final_button") else Verdict.Refuse("final_button")
            }
            labelNeedsConfirm(label)?.let { return Verdict.Confirm("label:$it") }
            val names = listOfNotNull(el?.text, el?.desc, step.label).filter { it.isNotBlank() }.distinct()
            if (names.ifEmpty { listOf("") }.any { grantsSomething(it, view.packageName) }) return Verdict.Confirm("grants_something")
        }
        if ((touches || step.action == StepAction.TYPE_TEXT) && choosesAddress(step, view)) return Verdict.Confirm("address_choice")
        if (step.risk == "medium" || step.risk == "high") return Verdict.Confirm("risk_${step.risk}")
        return Verdict.Allow
    }
}
