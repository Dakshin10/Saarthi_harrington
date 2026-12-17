package ai.saarthi.perception.privacy

import ai.saarthi.overlay.CardPlacement
import ai.saarthi.perception.ObservationId
import ai.saarthi.perception.OcrLine
import ai.saarthi.perception.OcrResult
import ai.saarthi.perception.privacy.SensitiveTerms.Category
import ai.saarthi.screen.ScreenNormalizer

/**
 * Selective Cloud Vision — classifies the CURRENT SCREEN (never the app) for cloud screenshot analysis.
 *
 * Decision order (first match wins):
 * 1. BLOCK_CLOUD: secure window; a password field; an editable field whose own label/id names a credential
 *    (password, OTP, PIN, CVV, card number, Aadhaar/PAN, configured keyword); a short credential term or a
 *    login term next to an entry affordance (editable field, OTP digit boxes, digit keypad, or no
 *    accessibility tree at all); a payment-authorisation action ("Pay ₹499", "Confirm payment").
 * 2. LOCAL_ONLY_UNCERTAIN: OCR missing, failed, unverified or from another frame; no screen evidence; an
 *    unlabelled input inside a configured financial app.
 * 3. ALLOW_AFTER_REDACTION: private values found in OCR text (they are solid-filled by the plan).
 * 4. ALLOW_CLOUD: nothing private found.
 *
 * The package name is only a prior for rule 2 (unlabelled inputs); it never blocks a screen by itself.
 * Notification shade and Quick Settings ([SYSTEM_SHADE_PACKAGES]): notification titles, previews and senders
 * are private. Every OCR line there is filled except an exact system-control label ([SYSTEM_CONTROL_LABELS],
 * "Wi-Fi", "Flashlight", ...), whatever the accessibility tree says; icons stay visible.
 * For both ALLOW decisions the plan also fills editable-field content and every OCR line that is not a
 * short label of an actionable control (message bodies, page text). Icons, images and layout stay.
 * Pure Kotlin; nothing here leaves the phone.
 */
object ScreenRiskClassifier {
    const val POLICY_VERSION = "2026-12-13"

    enum class Decision {
        ALLOW_CLOUD, ALLOW_AFTER_REDACTION, BLOCK_CLOUD, LOCAL_ONLY_UNCERTAIN;

        val uploadable: Boolean get() = this == ALLOW_CLOUD || this == ALLOW_AFTER_REDACTION
    }

    enum class Reason {
        SECURE_WINDOW, PASSWORD_FIELD, OTP_ENTRY, PIN_ENTRY, CARD_SECURITY_ENTRY, PAYMENT_CARD_ENTRY,
        GOV_ID_ENTRY, AUTH_ENTRY, PAYMENT_AUTHORISATION, SENSITIVE_INPUT,
        OCR_UNAVAILABLE, OCR_FAILED, OCR_STALE, NO_SCREEN_EVIDENCE, UNCLASSIFIED_INPUT_IN_FINANCIAL_APP,
        PRIVATE_VALUES_REDACTED, CONTENT_TEXT_REDACTED, EDITABLE_CONTENT_REDACTED,
    }

    /** Reasons that make a screen BLOCK_CLOUD. The server refuses any request that reports one. */
    val BLOCKING: Set<Reason> = setOf(
        Reason.SECURE_WINDOW, Reason.PASSWORD_FIELD, Reason.OTP_ENTRY, Reason.PIN_ENTRY, Reason.CARD_SECURITY_ENTRY,
        Reason.PAYMENT_CARD_ENTRY, Reason.GOV_ID_ENTRY, Reason.AUTH_ENTRY, Reason.PAYMENT_AUTHORISATION, Reason.SENSITIVE_INPUT,
    )

    data class Evidence(
        /** The captured frame's observation. OCR must come from this same frame. */
        val observation: ObservationId,
        val nodes: List<ScreenNormalizer.RawNode>,
        /** OCR of the frame, boxes in FRAME px. Null = not run. */
        val ocr: OcrResult?,
        val ocrEngineVerified: Boolean,
        val secureWindow: Boolean = false,
        val financialPackages: Set<String> = emptySet(),
        val extraSensitiveKeywords: Set<String> = emptySet(),
    )

    /** What to solid-fill. Applied to real pixels by ScreenshotRedactor; verified after filling. */
    data class RedactionPlan(
        val observation: ObservationId,
        val ocrBoxesFramePx: List<CardPlacement.RectF>,
        val protectedDisplayPx: List<CardPlacement.RectF>,
        val privateValueLines: Int,
        val contentLines: Int,
        val keptLabelLines: Int,
    )

    data class Result(
        val decision: Decision,
        val reasons: List<Reason>,
        val observation: ObservationId,
        val plan: RedactionPlan? = null,
        val policyVersion: String = POLICY_VERSION,
    )

    fun classify(e: Evidence): Result {
        val nodes = screenNodes(e.nodes)
        val blocking = blockingReasons(nodes, e.secureWindow, e.extraSensitiveKeywords, okOcrLines(e))
        if (blocking.isNotEmpty()) return Result(Decision.BLOCK_CLOUD, blocking, e.observation)

        val ocrProblem = ocrProblem(e)
        if (ocrProblem != null) return Result(Decision.LOCAL_ONLY_UNCERTAIN, listOf(ocrProblem), e.observation)
        val lines = (e.ocr as OcrResult.Success).lines
        if (nodes.none { hasLabel(it) } && lines.isEmpty()) {
            return Result(Decision.LOCAL_ONLY_UNCERTAIN, listOf(Reason.NO_SCREEN_EVIDENCE), e.observation)
        }
        if (e.observation.packageName in e.financialPackages && nodes.any { isEditable(it) && purposeUnknown(it) }) {
            return Result(Decision.LOCAL_ONLY_UNCERTAIN, listOf(Reason.UNCLASSIFIED_INPUT_IN_FINANCIAL_APP), e.observation)
        }

        val plan = plan(e.observation, nodes, lines, shade = e.observation.packageName in SYSTEM_SHADE_PACKAGES)
        val reasons = buildList {
            if (plan.privateValueLines > 0) add(Reason.PRIVATE_VALUES_REDACTED)
            if (plan.contentLines > 0) add(Reason.CONTENT_TEXT_REDACTED)
            if (plan.protectedDisplayPx.isNotEmpty()) add(Reason.EDITABLE_CONTENT_REDACTED)
        }
        val decision = if (plan.privateValueLines > 0) Decision.ALLOW_AFTER_REDACTION else Decision.ALLOW_CLOUD
        return Result(decision, reasons, e.observation, plan)
    }

    /**
     * Accessibility-only re-check of the LIVE screen right before transmission (no OCR, no pixels).
     * Returns the blocking reasons; empty means the live tree shows no sensitive interaction.
     */
    fun liveBlockingReasons(nodes: List<ScreenNormalizer.RawNode>, secureWindow: Boolean = false): List<Reason> =
        blockingReasons(screenNodes(nodes), secureWindow, emptySet(), emptyList())

    /** True when the live tree has at least one visible app node with text or a description. */
    fun hasReadableTree(nodes: List<ScreenNormalizer.RawNode>): Boolean = screenNodes(nodes).any { hasLabel(it) }

    /** True when a visible input names no known purpose (not search/URL/compose, no sensitive term). */
    fun hasUnclassifiedInput(nodes: List<ScreenNormalizer.RawNode>): Boolean =
        screenNodes(nodes).any { isEditable(it) && purposeUnknown(it) }

    /** Short visible texts (not editable, not chat bodies): labels, headings, buttons. */
    fun shortScreenTexts(nodes: List<ScreenNormalizer.RawNode>): List<String> =
        screenNodes(nodes).filter { !isEditable(it) && !isChatBody(it) }
            .flatMap { listOfNotNull(it.text, it.desc) }.filter(::isShort)

    // ---- blocking rules -------------------------------------------------------------------------------

    private fun blockingReasons(
        nodes: List<ScreenNormalizer.RawNode>,
        secureWindow: Boolean,
        extraKeywords: Set<String>,
        ocrLines: List<OcrLine>,
    ): List<Reason> {
        val out = LinkedHashSet<Reason>()
        if (secureWindow) out += Reason.SECURE_WINDOW
        if (nodes.any { it.isPassword }) out += Reason.PASSWORD_FIELD

        val editables = nodes.filter(::isEditable)
        for (ed in editables) {
            val purpose = purposeOf(ed)
            SensitiveTerms.categoriesIn(purpose).mapNotNullTo(out) { reasonFor(it) }
            if (extraKeywords.any { SensitiveTerms.containsTerm(purpose, it) }) out += Reason.SENSITIVE_INPUT
        }

        val noTree = nodes.none { hasLabel(it) }
        val otpBoxes = hasOtpBoxes(editables)
        // Search, URL and compose boxes are not credential entry: a "Sign in" link beside a browser's URL bar is ordinary.
        val entryEditables = editables.filter { it.isPassword || !isGenericInput(it) }
        val affordance = entryEditables.isNotEmpty() || otpBoxes || hasDigitKeypad(nodes) || noTree
        if (otpBoxes) out += Reason.OTP_ENTRY

        // Short texts (labels, headings, instructions); long texts are message or page bodies: redacted, not blocking.
        val ocrTexts = if (noTree) ocrLines.map { it.text } else emptyList()
        val shortTexts = nodes.filter { !isEditable(it) && !isChatBody(it) }.flatMap { listOfNotNull(it.text, it.desc) } + ocrTexts
        for (t in shortTexts.filter(::isShort)) {
            for (cat in SensitiveTerms.categoriesIn(t)) {
                when (cat) {
                    Category.AUTH -> if (entryEditables.isNotEmpty() || noTree) out += Reason.AUTH_ENTRY
                    Category.PAYMENT_AUTH -> Unit // actions only, below
                    else -> if (affordance) reasonFor(cat)?.let(out::add)
                }
            }
        }
        val actionTexts = nodes.filter(::isActionable).flatMap { listOfNotNull(it.text, it.desc) } + ocrTexts
        if (actionTexts.any { SensitiveTerms.isPaymentAction(it) }) out += Reason.PAYMENT_AUTHORISATION
        return out.toList()
    }

    private fun reasonFor(c: Category): Reason? = when (c) {
        Category.PASSWORD -> Reason.PASSWORD_FIELD
        Category.OTP -> Reason.OTP_ENTRY
        Category.PIN -> Reason.PIN_ENTRY
        Category.CARD_SECURITY -> Reason.CARD_SECURITY_ENTRY
        Category.PAYMENT_CARD -> Reason.PAYMENT_CARD_ENTRY
        Category.GOV_ID -> Reason.GOV_ID_ENTRY
        Category.AUTH -> Reason.AUTH_ENTRY
        Category.PAYMENT_AUTH -> Reason.PAYMENT_AUTHORISATION
    }

    /** 4+ similar narrow inputs on one row: OTP / PIN digit boxes, in any language. */
    private fun hasOtpBoxes(editables: List<ScreenNormalizer.RawNode>): Boolean {
        val boxes = editables.mapNotNull { n -> n.boundsNorm.takeIf { it.size == 4 } }
            .filter { (it[2] - it[0]) in 0.01..0.16 }
        return boxes.groupBy { (it[1] * 30).toInt() }.values.any { row ->
            row.size >= 4 && row.maxOf { it[2] - it[0] } <= row.minOf { it[2] - it[0] } * 1.35
        }
    }

    /** At least 9 distinct single digits as their own nodes: a PIN pad (or a dialer; terms decide). */
    private fun hasDigitKeypad(nodes: List<ScreenNormalizer.RawNode>): Boolean =
        nodes.mapNotNull { n -> (n.text ?: n.desc)?.trim()?.takeIf { it.length == 1 && it[0].isDigit() } }.toSet().size >= 9

    // ---- uncertainty ----------------------------------------------------------------------------------

    private fun okOcrLines(e: Evidence): List<OcrLine> =
        (e.ocr as? OcrResult.Success)?.takeIf { ocrProblem(e) == null }?.lines.orEmpty()

    private fun ocrProblem(e: Evidence): Reason? = when (val r = e.ocr) {
        null -> Reason.OCR_UNAVAILABLE
        is OcrResult.Failure -> Reason.OCR_FAILED
        is OcrResult.Success -> when {
            !e.ocrEngineVerified -> Reason.OCR_UNAVAILABLE
            r.observationId == null || r.observationId != e.observation -> Reason.OCR_STALE
            r.lines.any { it.observationId != null && it.observationId != e.observation } -> Reason.OCR_STALE
            else -> null
        }
    }

    private fun purposeUnknown(n: ScreenNormalizer.RawNode): Boolean =
        SensitiveTerms.categoriesIn(purposeOf(n)).isEmpty() && !isGenericInput(n)

    private fun isGenericInput(n: ScreenNormalizer.RawNode): Boolean {
        val p = SensitiveTerms.normalize(purposeOf(n))
        return GENERIC_INPUT_HINTS.any { it in p }
    }

    // ---- redaction plan -------------------------------------------------------------------------------

    private fun plan(
        obs: ObservationId,
        nodes: List<ScreenNormalizer.RawNode>,
        lines: List<OcrLine>,
        shade: Boolean = false,
    ): RedactionPlan {
        // On the shade, app-provided labels are not trusted (a notification title is "clickable" text).
        val labels = if (shade) {
            SYSTEM_CONTROL_LABELS
        } else {
            nodes.filter(::isLabelNode).flatMap { listOfNotNull(it.text, it.desc) }
                .map(::matchKey).filter { it.isNotEmpty() && isShort(it) }.toSet()
        }
        val fill = ArrayList<CardPlacement.RectF>()
        var privateLines = 0
        var contentLines = 0
        var kept = 0
        for (line in lines) {
            val key = matchKey(line.text)
            val isLabel = if (shade) {
                key in labels // exact system-control words only
            } else {
                key.length >= 2 && (key in labels || (key.length >= 3 && labels.any { it.contains(key) }))
            }
            when {
                PrivateValueDetector.isPrivate(line.text) -> {
                    fill += padded(line.boxPx)
                    privateLines++
                }
                isLabel -> kept++
                else -> {
                    fill += padded(line.boxPx)
                    contentLines++
                }
            }
        }
        val w = obs.displayWidthPx.toDouble()
        val h = obs.displayHeightPx.toDouble()
        val protected = nodes.filter(::isEditable).mapNotNull { n ->
            n.boundsNorm.takeIf { it.size == 4 }?.let { b ->
                CardPlacement.RectF((b[0] * w).toFloat(), (b[1] * h).toFloat(), (b[2] * w).toFloat(), (b[3] * h).toFloat())
            }
        }
        return RedactionPlan(obs, fill, protected, privateLines, contentLines, kept)
    }

    /**
     * OCR line boxes can be tight and clip ascenders, descenders or the first/last glyph (measured on the
     * S24 FE: up to 5.7% of a low-contrast value's ink outside its box). Every filled box grows by
     * [FILL_PAD_FRACTION] of its height on each side (at least [FILL_PAD_MIN_PX]). More fill, never less.
     */
    private fun padded(r: CardPlacement.RectF): CardPlacement.RectF {
        val d = maxOf(FILL_PAD_MIN_PX, (r.bottom - r.top) * FILL_PAD_FRACTION)
        return CardPlacement.RectF(maxOf(0f, r.left - d), maxOf(0f, r.top - d), r.right + d, r.bottom + d)
    }

    /** System UI that draws the notification shade and Quick Settings (AOSP, One UI, most OEMs). */
    val SYSTEM_SHADE_PACKAGES = setOf("com.android.systemui")

    /**
     * Generic Quick Settings words that may stay readable on the shade (lower case, as [matchKey] makes them).
     * Exact matches only: a notification line that merely contains one of them is still filled.
     */
    val SYSTEM_CONTROL_LABELS = setOf(
        "wi fi", "wifi", "internet", "mobile data", "bluetooth", "flashlight", "torch", "airplane mode", "aeroplane mode",
        "flight mode", "do not disturb", "auto rotate", "portrait", "location", "hotspot", "mobile hotspot",
        "battery saver", "power saving", "power saving mode", "screen recorder", "screen record", "cast", "smart view",
        "screen cast", "nfc", "dark mode", "dark theme", "eye comfort shield", "night light", "sound", "vibrate", "mute",
        "quick share", "nearby share", "data saver", "edit", "settings", "on", "off",
    )

    const val FILL_PAD_FRACTION = 0.25f
    const val FILL_PAD_MIN_PX = 4f

    // ---- node helpers ---------------------------------------------------------------------------------

    private val ACTION_ROLES = setOf("button", "image_button", "checkbox", "switch", "toggle", "radio", "tab", "menu_item", "link", "spinner")
    /** Inputs for search, addresses and messages. Never credential entry by themselves. */
    private val GENERIC_INPUT_HINTS = listOf(
        "search", "find", "filter", "url", "address bar", "omnibox", "location bar", "compose", "type a message",
        "message", "chat", "comment", "reply", "caption", "खोज", "தேடு",
    )
    private val CHAT_BODY_ID_HINTS = listOf("message_text", "single_msg_tv", "chat_preview", "snippet", "conversations_row", "msg_body", "message_body")

    private fun screenNodes(nodes: List<ScreenNormalizer.RawNode>) =
        nodes.filter { it.visible && it.windowKind == "application" && !ScreenNormalizer.isOwnOverlay(it) }

    private fun isEditable(n: ScreenNormalizer.RawNode) = n.editable || n.isPassword || n.role == "edit_text"
    private fun isActionable(n: ScreenNormalizer.RawNode) = !isEditable(n) && (n.clickable || n.role in ACTION_ROLES)
    private fun hasLabel(n: ScreenNormalizer.RawNode) = !n.text.isNullOrBlank() || !n.desc.isNullOrBlank()
    private fun isChatBody(n: ScreenNormalizer.RawNode) =
        n.fromChatContainer || CHAT_BODY_ID_HINTS.any { n.viewId.orEmpty().lowercase().contains(it) }

    /** Text the app itself renders on a control: kept visible for grounding. */
    private fun isLabelNode(n: ScreenNormalizer.RawNode) =
        !isEditable(n) && !isChatBody(n) && (isActionable(n) || n.clickableAncestorId != null)

    private fun purposeOf(n: ScreenNormalizer.RawNode): String {
        val id = n.viewId.orEmpty().substringAfter(":id/").replace('_', ' ').replace('-', ' ')
        return listOfNotNull(n.text, n.desc, id).joinToString(" ")
    }

    private fun isShort(t: String) = t.length <= 40 && t.trim().split(Regex("\\s+")).size <= 6

    private fun matchKey(s: String?): String =
        s.orEmpty().lowercase().replace(Regex("[^\\p{L}\\p{N} ]"), " ").replace(Regex("\\s+"), " ").trim()
}
