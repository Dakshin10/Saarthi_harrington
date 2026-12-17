package ai.saarthi.companion.memory

/**
 * Turns a spoken or typed name into a matching key so "Ravi", "ரவி", "रवि", "ರವಿ", "రవి" and
 * "രവി" meet. Steps: NFC, lowercase, Tamil/Devanagari/Kannada/Telugu/Malayalam to Latin
 * (inherent a, pulli/virama, Malayalam chillu letters, Hindi final schwa),
 * then a phonetic skeleton (voiced to unvoiced, aspirates dropped, long vowels shortened,
 * doubled letters collapsed). Pure Kotlin, no Android dependency.
 */
object MemoryNormalizer {
    fun normalize(raw: String): String {
        val composed = java.text.Normalizer.normalize(raw, java.text.Normalizer.Form.NFC)
        val latin = composed.lowercase().split(Regex("""\s+""")).joinToString(" ") { transliterate(it) }
        return skeleton(latin)
    }

    private fun transliterate(word: String): String {
        val out = StringBuilder()
        var inherent = false
        var devanagari = false
        for (ch in word) {
            val cons = TAMIL_CONS[ch] ?: HINDI_CONS[ch] ?: KANNADA_CONS[ch] ?: TELUGU_CONS[ch] ?: MALAYALAM_CONS[ch]
            when {
                cons != null -> {
                    devanagari = ch in HINDI_CONS
                    out.append(cons).append('a')
                    inherent = true
                    continue
                }
                ch in SIGNS -> {
                    if (inherent) out.setLength(out.length - 1)
                    out.append(SIGNS.getValue(ch))
                }
                ch in KILLERS -> if (inherent) out.setLength(out.length - 1)
                ch in VOWELS -> out.append(VOWELS.getValue(ch))
                ch in CHILLU -> out.append(CHILLU.getValue(ch))
                ch in NASALS -> out.append(NASALS.getValue(ch))
                ch == NUKTA -> continue
                else -> out.append(ch)
            }
            inherent = false
        }
        // Hindi drops the final inherent vowel: राम is "ram", not "rama".
        if (inherent && devanagari && out.length > 2) out.setLength(out.length - 1)
        return out.toString()
    }

    private fun skeleton(latin: String): String {
        var s = latin.replace(Regex("""[^a-z0-9 ]"""), "")
        s = s.replace("zh", "l").replace("ch", "s").replace("sh", "s")
            .replace(Regex("""([kgtdpbj])h"""), "$1")
        s = s.replace('g', 'k').replace('d', 't').replace('b', 'p').replace('w', 'v').replace('z', 's')
        s = s.replace("ee", "i").replace("oo", "u")
        s = s.replace(Regex("""([a-z])\1+"""), "$1")
        return s.replace(Regex("""\s+"""), " ").trim()
    }

    private const val NUKTA = '़'
    // Tamil pulli; Devanagari, Kannada, Telugu, Malayalam virama.
    private val KILLERS = setOf('்', '्', '್', '్', '്')

    private val TAMIL_CONS = mapOf(
        'க' to "k", 'ங' to "ng", 'ச' to "s", 'ஞ' to "nj", 'ட' to "t", 'ண' to "n", 'த' to "t",
        'ந' to "n", 'ப' to "p", 'ம' to "m", 'ய' to "y", 'ர' to "r", 'ல' to "l", 'வ' to "v",
        'ழ' to "l", 'ள' to "l", 'ற' to "r", 'ன' to "n", 'ஜ' to "j", 'ஷ' to "sh", 'ஸ' to "s",
        'ஹ' to "h",
    )

    private val HINDI_CONS = mapOf(
        'क' to "k", 'ख' to "kh", 'ग' to "g", 'घ' to "gh", 'ङ' to "n", 'च' to "ch", 'छ' to "chh",
        'ज' to "j", 'झ' to "jh", 'ञ' to "n", 'ट' to "t", 'ठ' to "th", 'ड' to "d", 'ढ' to "dh",
        'ण' to "n", 'त' to "t", 'थ' to "th", 'द' to "d", 'ध' to "dh", 'न' to "n", 'प' to "p",
        'फ' to "ph", 'ब' to "b", 'भ' to "bh", 'म' to "m", 'य' to "y", 'र' to "r", 'ल' to "l",
        'व' to "v", 'श' to "sh", 'ष' to "sh", 'स' to "s", 'ह' to "h",
    )

    private val KANNADA_CONS = mapOf(
        'ಕ' to "k", 'ಖ' to "kh", 'ಗ' to "g", 'ಘ' to "gh", 'ಙ' to "ng", 'ಚ' to "ch", 'ಛ' to "chh",
        'ಜ' to "j", 'ಝ' to "jh", 'ಞ' to "nj", 'ಟ' to "t", 'ಠ' to "th", 'ಡ' to "d", 'ಢ' to "dh",
        'ಣ' to "n", 'ತ' to "t", 'ಥ' to "th", 'ದ' to "d", 'ಧ' to "dh", 'ನ' to "n", 'ಪ' to "p",
        'ಫ' to "ph", 'ಬ' to "b", 'ಭ' to "bh", 'ಮ' to "m", 'ಯ' to "y", 'ರ' to "r", 'ಱ' to "r",
        'ಲ' to "l", 'ಳ' to "l", 'ೞ' to "l", 'ವ' to "v", 'ಶ' to "sh", 'ಷ' to "sh", 'ಸ' to "s", 'ಹ' to "h",
    )

    private val TELUGU_CONS = mapOf(
        'క' to "k", 'ఖ' to "kh", 'గ' to "g", 'ఘ' to "gh", 'ఙ' to "ng", 'చ' to "ch", 'ఛ' to "chh",
        'జ' to "j", 'ఝ' to "jh", 'ఞ' to "nj", 'ట' to "t", 'ఠ' to "th", 'డ' to "d", 'ఢ' to "dh",
        'ణ' to "n", 'త' to "t", 'థ' to "th", 'ద' to "d", 'ధ' to "dh", 'న' to "n", 'ప' to "p",
        'ఫ' to "ph", 'బ' to "b", 'భ' to "bh", 'మ' to "m", 'య' to "y", 'ర' to "r", 'ఱ' to "r",
        'ల' to "l", 'ళ' to "l", 'వ' to "v", 'శ' to "sh", 'ష' to "sh", 'స' to "s", 'హ' to "h",
    )

    private val MALAYALAM_CONS = mapOf(
        'ക' to "k", 'ഖ' to "kh", 'ഗ' to "g", 'ഘ' to "gh", 'ങ' to "ng", 'ച' to "ch", 'ഛ' to "chh",
        'ജ' to "j", 'ഝ' to "jh", 'ഞ' to "nj", 'ട' to "t", 'ഠ' to "th", 'ഡ' to "d", 'ഢ' to "dh",
        'ണ' to "n", 'ത' to "t", 'ഥ' to "th", 'ദ' to "d", 'ധ' to "dh", 'ന' to "n", 'പ' to "p",
        'ഫ' to "ph", 'ബ' to "b", 'ഭ' to "bh", 'മ' to "m", 'യ' to "y", 'ര' to "r", 'റ' to "r",
        'ല' to "l", 'ള' to "l", 'ഴ' to "l", 'വ' to "v", 'ശ' to "sh", 'ഷ' to "sh", 'സ' to "s", 'ഹ' to "h",
    )

    /** Malayalam chillu letters: a consonant with no vowel after it. */
    private val CHILLU = mapOf('ൺ' to "n", 'ൻ' to "n", 'ർ' to "r", 'ൽ' to "l", 'ൾ' to "l", 'ൿ' to "k")

    private val VOWELS = mapOf(
        'அ' to "a", 'ஆ' to "aa", 'இ' to "i", 'ஈ' to "ii", 'உ' to "u", 'ஊ' to "uu", 'எ' to "e",
        'ஏ' to "ee", 'ஐ' to "ai", 'ஒ' to "o", 'ஓ' to "oo", 'ஔ' to "au",
        'अ' to "a", 'आ' to "aa", 'इ' to "i", 'ई' to "ii", 'उ' to "u", 'ऊ' to "uu", 'ऋ' to "ri",
        'ए' to "e", 'ऐ' to "ai", 'ओ' to "o", 'औ' to "au",
        'ಅ' to "a", 'ಆ' to "aa", 'ಇ' to "i", 'ಈ' to "ii", 'ಉ' to "u", 'ಊ' to "uu", 'ಋ' to "ri",
        'ಎ' to "e", 'ಏ' to "ee", 'ಐ' to "ai", 'ಒ' to "o", 'ಓ' to "oo", 'ಔ' to "au",
        'అ' to "a", 'ఆ' to "aa", 'ఇ' to "i", 'ఈ' to "ii", 'ఉ' to "u", 'ఊ' to "uu", 'ఋ' to "ri",
        'ఎ' to "e", 'ఏ' to "ee", 'ఐ' to "ai", 'ఒ' to "o", 'ఓ' to "oo", 'ఔ' to "au",
        'അ' to "a", 'ആ' to "aa", 'ഇ' to "i", 'ഈ' to "ii", 'ഉ' to "u", 'ഊ' to "uu", 'ഋ' to "ri",
        'എ' to "e", 'ഏ' to "ee", 'ഐ' to "ai", 'ഒ' to "o", 'ഓ' to "oo", 'ഔ' to "au",
    )

    private val SIGNS = mapOf(
        'ா' to "aa", 'ி' to "i", 'ீ' to "ii", 'ு' to "u", 'ூ' to "uu", 'ெ' to "e", 'ே' to "ee",
        'ை' to "ai", 'ொ' to "o", 'ோ' to "oo", 'ௌ' to "au",
        'ा' to "aa", 'ि' to "i", 'ी' to "ii", 'ु' to "u", 'ू' to "uu", 'ृ' to "ri", 'े' to "e",
        'ै' to "ai", 'ो' to "o", 'ौ' to "au",
        'ಾ' to "aa", 'ಿ' to "i", 'ೀ' to "ii", 'ು' to "u", 'ೂ' to "uu", 'ೃ' to "ri", 'ೆ' to "e",
        'ೇ' to "ee", 'ೈ' to "ai", 'ೊ' to "o", 'ೋ' to "oo", 'ೌ' to "au",
        'ా' to "aa", 'ి' to "i", 'ీ' to "ii", 'ు' to "u", 'ూ' to "uu", 'ృ' to "ri", 'ె' to "e",
        'ే' to "ee", 'ై' to "ai", 'ొ' to "o", 'ో' to "oo", 'ౌ' to "au",
        'ാ' to "aa", 'ി' to "i", 'ീ' to "ii", 'ു' to "u", 'ൂ' to "uu", 'ൃ' to "ri", 'െ' to "e",
        'േ' to "ee", 'ൈ' to "ai", 'ൊ' to "o", 'ോ' to "oo", 'ൌ' to "au", 'ൗ' to "au",
    )

    private val NASALS = mapOf(
        'ं' to "n", 'ँ' to "n", 'ः' to "h", 'ஃ' to "h",
        'ಂ' to "n", 'ಃ' to "h", 'ం' to "n", 'ఁ' to "n", 'ః' to "h",
        // Malayalam anusvara is said "m" (സഹായം = sahaayam).
        'ം' to "m", 'ഃ' to "h",
    )
}

/** Relation words a senior may say instead of a name, in EN/TA/HI/KN/TE/ML (NEEDS NATIVE REVIEW). */
object AliasSeeds {
    private val BY_RELATION: Map<String, List<Pair<String, String>>> = mapOf(
        "son" to listOf(
            "son" to "en", "my son" to "en",
            "magan" to "ta", "paiyan" to "ta", "periya paiyan" to "ta", "chinna paiyan" to "ta",
            "மகன்" to "ta", "பையன்" to "ta",
            "beta" to "hi", "bete" to "hi", "बेटा" to "hi", "बेटे" to "hi",
            "maga" to "kn", "ಮಗ" to "kn",
            "koduku" to "te", "కొడుకు" to "te", "abbayi" to "te", "అబ్బాయి" to "te",
            "makan" to "ml", "മകൻ" to "ml", "mon" to "ml", "മോൻ" to "ml",
        ),
        "daughter" to listOf(
            "daughter" to "en", "my daughter" to "en",
            "magal" to "ta", "ponnu" to "ta", "மகள்" to "ta", "பொண்ணு" to "ta",
            "beti" to "hi", "bitiya" to "hi", "बेटी" to "hi", "बिटिया" to "hi",
            "magalu" to "kn", "ಮಗಳು" to "kn",
            "kuthuru" to "te", "కూతురు" to "te", "ammayi" to "te", "అమ్మాయి" to "te",
            "makal" to "ml", "മകൾ" to "ml", "mol" to "ml", "മോൾ" to "ml",
        ),
        "grandson" to listOf(
            "grandson" to "en", "peran" to "ta", "பேரன்" to "ta",
            "pota" to "hi", "pote" to "hi", "nati" to "hi", "पोता" to "hi", "पोते" to "hi", "नाती" to "hi",
            "mommaga" to "kn", "ಮೊಮ್ಮಗ" to "kn",
            "manavadu" to "te", "మనవడు" to "te",
            "kochumakan" to "ml", "കൊച്ചുമകൻ" to "ml",
        ),
        "granddaughter" to listOf(
            "granddaughter" to "en", "pethi" to "ta", "பேத்தி" to "ta",
            "poti" to "hi", "natin" to "hi", "पोती" to "hi", "नातिन" to "hi",
            "mommagalu" to "kn", "ಮೊಮ್ಮಗಳು" to "kn",
            "manavaralu" to "te", "మనవరాలు" to "te",
            "kochumakal" to "ml", "കൊച്ചുമകൾ" to "ml",
        ),
        "nephew" to listOf(
            "nephew" to "en", "marumagan" to "ta", "மருமகன்" to "ta",
            "bhatija" to "hi", "bhanja" to "hi", "भतीजा" to "hi", "भांजा" to "hi",
            "sodaraliya" to "kn", "ಸೋದರಳಿಯ" to "kn",
            "menalludu" to "te", "మేనల్లుడు" to "te",
            "marumakan" to "ml", "മരുമകൻ" to "ml",
        ),
        "niece" to listOf(
            "niece" to "en", "marumagal" to "ta", "மருமகள்" to "ta",
            "bhatiji" to "hi", "bhanji" to "hi", "भतीजी" to "hi", "भांजी" to "hi",
            "sodarasose" to "kn", "ಸೋದರಸೊಸೆ" to "kn",
            "menakodalu" to "te", "మేనకోడలు" to "te",
            "marumakal" to "ml", "മരുമകൾ" to "ml",
        ),
        "sibling" to listOf(
            "brother" to "en", "sister" to "en",
            "anna" to "ta", "thambi" to "ta", "akka" to "ta", "thangai" to "ta",
            "அண்ணா" to "ta", "தம்பி" to "ta", "அக்கா" to "ta", "தங்கை" to "ta",
            "bhai" to "hi", "bhaiya" to "hi", "didi" to "hi", "behen" to "hi",
            "भाई" to "hi", "भैया" to "hi", "दीदी" to "hi", "बहन" to "hi",
            "ಅಣ್ಣ" to "kn", "thamma" to "kn", "ತಮ್ಮ" to "kn", "ಅಕ್ಕ" to "kn", "thangi" to "kn", "ತಂಗಿ" to "kn",
            "అన్న" to "te", "thammudu" to "te", "తమ్ముడు" to "te", "అక్క" to "te", "chelli" to "te", "చెల్లి" to "te",
            "chettan" to "ml", "ചേട്ടൻ" to "ml", "aniyan" to "ml", "അനിയൻ" to "ml",
            "chechi" to "ml", "ചേച്ചി" to "ml", "aniyathi" to "ml", "അനിയത്തി" to "ml",
        ),
        "spouse" to listOf(
            "husband" to "en", "wife" to "en",
            "veetukarar" to "ta", "manaivi" to "ta", "வீட்டுக்காரர்" to "ta", "மனைவி" to "ta",
            "pati" to "hi", "patni" to "hi", "पति" to "hi", "पत्नी" to "hi",
            "yajamanaru" to "kn", "ಯಜಮಾನರು" to "kn", "hendathi" to "kn", "ಹೆಂಡತಿ" to "kn",
            "bharta" to "te", "భర్త" to "te", "bharya" to "te", "భార్య" to "te",
            "bharthavu" to "ml", "ഭർത്താവ്" to "ml", "ഭാര്യ" to "ml",
        ),
        // Maga port C18: the benchmark showed "call the doctor" found nobody.
        "doctor" to listOf(
            "doctor" to "en", "the doctor" to "en", "my doctor" to "en",
            "daktar" to "ta", "டாக்டர்" to "ta", "மருத்துவர்" to "ta",
            "doctor sahab" to "hi", "डॉक्टर" to "hi", "डाक्टर" to "hi",
            "ಡಾಕ್ಟರ್" to "kn", "ವೈದ್ಯರು" to "kn",
            "డాక్టర్" to "te", "వైద్యుడు" to "te",
            "ഡോക്ടർ" to "ml", "വൈദ്യൻ" to "ml",
        ),
    )

    val RELATIONS: Set<String> get() = BY_RELATION.keys

    fun forRelation(relation: String?): List<Pair<String, String>> = BY_RELATION[relation].orEmpty()

    /** The person's own name plus every relation word for them. */
    fun aliasesFor(name: String, relation: String?): List<Pair<String, String>> =
        listOf(name to "any") + forRelation(relation)
}
