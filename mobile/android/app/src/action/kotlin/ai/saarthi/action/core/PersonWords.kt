package ai.saarthi.action.core

import java.text.Normalizer
import kotlin.math.abs

/**
 * Is this saved name the person the user asked for? Every word the user said must be a whole word
 * of the saved name ("Nihil" fits "Nihil Mukkesh"), with one wrong letter allowed in longer words,
 * because speech recognition writes "Nikhil" for "Nihil". The server uses the same rule
 * (backend/app/agent/person_names.py).
 */
object PersonWords {
    private const val MIN_WORD = 3
    private const val MIN_FUZZY = 5
    private const val MAX_NAME_WORDS = 4
    private val TRIGGER = setOf(
        "to", "with", "tell", "message", "text", "inform", "let", "call", "phone", "ring", "dial",
        "khol", "kol", "cole", "kall", // how speech recognition may write "call"
    )
    private val OWN = setOf("my", "the", "our")
    private val STOP = setOf(
        "on", "in", "via", "through", "using", "by", "that", "saying", "know", "i", "we", "now", "please", "and",
        "up", "a",
    )
    private val SEVERAL = Regex("[,&]|\\band\\b", RegexOption.IGNORE_CASE)

    /** The people a request may name: the words after "to", "tell", "call" and the like. */
    fun namedIn(goal: String): List<List<String>> {
        val said = words(goal.replace(Regex("(?<=\\p{L})['’](?=\\p{L})"), " "))
        return said.indices.filter { said[it] in TRIGGER }.mapNotNull { at ->
            said.drop(at + 1).dropWhile { it in OWN }.takeWhile { it !in STOP && it !in TRIGGER }
                .take(MAX_NAME_WORDS).takeIf { who -> who.any { it.length >= MIN_WORD } }
        }
    }

    fun fits(label: String, who: List<String>): Boolean {
        if (who.isEmpty() || SEVERAL.containsMatchIn(label)) return false
        val saved = words(label)
        return who.all { s -> saved.any { sameWord(s, it) } }
    }

    private fun words(text: String): List<String> =
        Normalizer.normalize(text, Normalizer.Form.NFC).lowercase()
            .split(Regex("[^\\p{L}\\p{M}\\p{N}]+")).filter { it.isNotEmpty() }

    private fun sameWord(said: String, saved: String): Boolean = said == saved ||
        (minOf(said.length, saved.length) >= MIN_FUZZY && said[0] == saved[0] && oneLetterApart(said, saved))

    private fun oneLetterApart(a: String, b: String): Boolean {
        if (abs(a.length - b.length) > 1) return false
        val start = a.commonPrefixWith(b).length
        if (a.length == b.length) return a.drop(start + 1) == b.drop(start + 1)
        val (short, long) = if (a.length < b.length) a to b else b to a
        return short.drop(start) == long.drop(start + 1)
    }
}
