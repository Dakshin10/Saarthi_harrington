package ai.saarthi.action.core

/**
 * Did the user type what was asked? Spaces, capitals and punctuation do not matter, and a long
 * word may have a slip or a second spelling ("biriyani"). Short words and anything with a digit
 * must be exact: "Ravi" is not "Rani", and a number has no second spelling.
 */
object TypedWords {
    private const val ONE_SLIP_FROM = 6
    private const val TWO_SLIPS_FROM = 11
    private val SEPARATORS = Regex("[^\\p{L}\\p{M}\\p{N}]+")

    fun words(text: String): List<String> = text.lowercase().split(SEPARATORS).filter { it.isNotEmpty() }

    /** [typed] has the asked words, in order and next to each other. */
    fun hold(asked: String, typed: String): Boolean {
        val want = words(asked)
        val have = words(typed)
        if (want.isEmpty()) return asked.isNotBlank() && asked.trim() in typed
        return (0..have.size - want.size).any { at -> want.indices.all { same(want[it], have[at + it]) } }
    }

    private fun same(want: String, have: String): Boolean {
        if (want == have) return true
        if (want.any(Char::isDigit) || have.any(Char::isDigit)) return false
        val slips = when {
            want.length >= TWO_SLIPS_FROM -> 2
            want.length >= ONE_SLIP_FROM -> 1
            else -> return false
        }
        return want.first() == have.first() && distance(want, have) <= slips
    }

    private fun distance(a: String, b: String): Int {
        var row = IntArray(b.length + 1) { it }
        for (i in 1..a.length) {
            val next = IntArray(b.length + 1)
            next[0] = i
            for (j in 1..b.length) {
                next[j] = minOf(next[j - 1] + 1, row[j] + 1, row[j - 1] + if (a[i - 1] == b[j - 1]) 0 else 1)
            }
            row = next
        }
        return row[b.length]
    }
}
