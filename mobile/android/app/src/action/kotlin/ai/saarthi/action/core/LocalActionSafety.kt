package ai.saarthi.action.core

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
        "com.android.permissioncontroller",
        "com.google.android.permissioncontroller",
        "com.android.packageinstaller",
        "com.google.android.packageinstaller",
    )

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
        "turn off", "disable",
        "அனுப்பு", "நீக்கு", "சேமி",
        "भेजें", "हटाएँ", "सहेजें",
    )

    sealed class Verdict {
        data object Allow : Verdict()
        data class Confirm(val reason: String) : Verdict()
        data class Refuse(val reason: String) : Verdict()
    }

    fun isDeniedPackage(pkg: String?): Boolean = pkg.isNullOrBlank() || pkg in DENY_PACKAGES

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

    /** Verdict for one step on the snapshot it was planned on. */
    fun check(step: ActStep, view: SnapshotView): Verdict {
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
            labelNeedsConfirm(label)?.let { return Verdict.Confirm("label:$it") }
        }
        if (step.risk == "medium" || step.risk == "high") return Verdict.Confirm("risk_${step.risk}")
        return Verdict.Allow
    }
}
