package ai.saarthi.action.core

/**
 * Hides text about the user's own life that a task does not need, before a screen leaves the phone:
 * full postal addresses, the name on the signed-in account, and the mails in a mail app's list.
 *
 * Whatever shares a word with the request is kept, because the task is about it.
 */
object PrivateText {
    const val ADDRESS = "[address]"
    const val MAIL = "[mail]"
    const val NAME = "[name]"

    private val MAIL_PACKAGES = setOf(
        "com.google.android.gm", "com.samsung.android.email.provider", "com.microsoft.office.outlook",
        "com.yahoo.mobile.client.android.mail",
    )

    /** Folders, tabs and the names of fields in a mail app, which stand in the same lists as the mails. */
    private val MAIL_PLACES = setOf(
        "inbox", "all inboxes", "primary", "promotions", "social", "updates", "forums", "starred", "snoozed",
        "important", "sent", "scheduled", "outbox", "drafts", "all mail", "spam", "bin", "trash", "junk", "archive",
        "compose", "compose email", "settings", "help & feedback", "labels", "create new", "manage labels", "unread",
        "from", "to", "cc", "bcc", "subject", "search in mail", "search", "attach files", "attach file", "send",
        "more options", "delete", "reply", "reply all", "forward", "back", "navigate up", "chat", "calendar", "contacts",
    )

    /** "Tamil Nadu 600027", "560 001": the PIN code that ends an Indian address. */
    private val PIN_CODE = Regex("""(?<![\d₹.,])[1-9]\d{2}\s?\d{3}(?![\d.])""")
    private val COUNTRY = Regex("""\bIndia\b""", RegexOption.IGNORE_CASE)
    private const val ADDRESS_PARTS = 3
    private val SIGNED_IN = Regex("""\b(signed in as|account of|profile (?:picture|photo) of)\s+[^\n,.]+""", RegexOption.IGNORE_CASE)
    private const val MIN_WORD = 3

    /** Words of a request that say what to do, not what it is about. */
    private val COMMON = setOf(
        "the", "and", "for", "from", "with", "open", "show", "find", "book", "ride", "take", "please", "get", "app",
        "india", "road", "street", "mail", "email", "read", "send", "you", "are", "this", "that", "new", "near",
    )

    fun mask(label: String?, packageName: String, inList: Boolean, isField: Boolean, goal: String): String? {
        if (label == null) return null
        val shown = SIGNED_IN.replace(label) { "${it.groupValues[1]} $NAME" }
        if (sharesAWord(shown, goal)) return shown
        if (packageName in MAIL_PACKAGES && inList && !isField && !isMailPlace(shown)) return MAIL
        return if (isAddress(shown)) withoutAddress(shown) else shown
    }

    /** "Inbox", "Inbox, 3 unread", "Drafts 12". */
    private fun isMailPlace(label: String): Boolean {
        val name = label.lowercase().substringBefore(',').trim().trimEnd { it.isDigit() || it == '+' || it == ' ' }
        return name.isEmpty() || name in MAIL_PLACES
    }

    private fun isAddress(label: String): Boolean =
        label.count { it == ',' } >= ADDRESS_PARTS - 1 && (PIN_CODE.containsMatchIn(label) || COUNTRY.containsMatchIn(label))

    /** "Home, 12 Some Street, Town 600001" stays "Home, [address]": the user calls the place by that name. */
    private fun withoutAddress(label: String): String {
        val first = label.substringBefore(',').trim()
        return if (first.any(Char::isDigit) || first.split(' ').size > 2) ADDRESS else "$first, $ADDRESS"
    }

    private fun sharesAWord(label: String, goal: String): Boolean {
        val asked = words(goal)
        return asked.isNotEmpty() && words(label).any { it in asked }
    }

    private fun words(text: String): Set<String> =
        text.lowercase().split(Regex("[^\\p{L}\\p{M}\\p{N}]+")).filter { it.length >= MIN_WORD && it !in COMMON }.toSet()
}
