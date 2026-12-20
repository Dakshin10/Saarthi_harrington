package ai.saarthi.companion.med

import ai.saarthi.companion.TemplateLines
import java.time.ZoneId

/** What to do with one thing the senior said, decided on the phone before any backend call. */
data class MedRoute(
    val kind: Kind,
    /** The line to say (from TemplateLines); null for NONE. */
    val text: String? = null,
    val ruleId: String? = null,
    /** DECLINE: the line offers to call the linked family member. */
    val offerFamily: Boolean = false,
    /** RED_FLAG and DECLINE: the linked family member's name when a number is saved, for a "Call <name>" button. */
    val family: String? = null,
    /** TAKEN / SNOOZE: the open doses meant. The caller closes or snoozes them through the engine. */
    val doseIds: List<String> = emptyList(),
    /** The answer asked something back; pass this as [MedQuestionRouter.route]'s pending on the next turn. */
    val followUp: Pending? = null,
) {
    enum class Kind { RED_FLAG, ANSWER, DECLINE, TAKEN, SNOOZE, NONE }

    /** An open follow-up question: "which one?" or "shall I tell you the rest?". */
    data class Pending(val kind: FollowUp, val offset: Int = 0)

    enum class FollowUp { WHICH_PURPOSE, WHICH_TAKEN, LIST_MORE }
}

/**
 * Medicine questions without the LLM. Order: red flag (always first), then "did I take it?" from
 * today's dose log, then "I took it" while a dose is open, then label-only answers built from
 * what the family saved (label, purpose, schedule), then a safe decline for any other medical
 * question. Everything else passes through (NONE). Never logs the text.
 *
 * "I took it" closes a dose only when the dose is open and the sentence is a plain first-person
 * claim about now: not negated, not a question or a rule ("should be taken twice a day"), no
 * other time ("this morning", "yesterday"), nobody else ("उसने"), and exactly one open dose fits
 * (by its label or saved purpose when a medicine is named). Asking for another or a double dose
 * is declined. Otherwise nothing is marked; the card's Taken button still works.
 */
class MedQuestionRouter(
    private val redFlags: RedFlagDetector,
    private val lines: TemplateLines,
    private val reminders: () -> List<MedReminder>,
    private val doses: () -> List<Dose>,
    private val familyName: () -> String?,
    private val clock: () -> Long,
    private val zone: () -> ZoneId,
) {
    /**
     * [pending]: the follow-up the previous answer asked (the caller keeps it for a short while).
     * A red flag still wins; an answer that does not fit the follow-up is routed as usual.
     */
    fun route(text: String, lang: String, pending: MedRoute.Pending? = null): MedRoute {
        redFlags.detect(text)?.let { return MedRoute(MedRoute.Kind.RED_FLAG, lines.text("redflag.ask", lang), it.ruleId, family = family()) }
        val t = " ${RedFlagRules.normalize(text)} "
        if (t.isBlank()) return MedRoute(MedRoute.Kind.NONE)
        val saved = reminders().filter { it.active }
        val named = saved.filter { r -> RedFlagRules.normalize(r.label).let { it.isNotEmpty() && t.contains(" $it ") } }
        val byId = saved.associateBy { it.id }
        val open = doses().filter { it.state.isOpen && it.reminderId in byId }
        val took = has(t, Phrases.TOOK)
        if (pending != null) answerFollowUp(pending, text, t, saved, named, open, byId, lang)?.let { return it }
        // "Remind me later" while a dose is waiting is a snooze, not reminder setup.
        if (open.isNotEmpty() && !took && has(t, Phrases.SNOOZE)) return snooze(open, lang)
        if (has(t, Phrases.SETUP)) return MedRoute(MedRoute.Kind.NONE)
        if (has(t, Phrases.LIST_ALL)) return list(saved, 0, lang)
        val medical = named.isNotEmpty() || has(t, Phrases.MEDICAL)
        val asked = has(t, Phrases.DID_TAKE) || (took && (text.contains('?') || has(t, Phrases.ASK)))
        val takeTalk = took || asked || has(t, Phrases.TAKE_VERB)
        if (takeTalk && has(t, Phrases.ANOTHER) && (medical || open.isNotEmpty())) return decline(lang)
        if (asked && (medical || words(t) <= SHORT_WORDS)) return MedRoute(MedRoute.Kind.ANSWER, status(byId, open, lang))
        if (took && open.isNotEmpty() && plainClaim(t)) return taken(open, t, named, byId, lang)
        return when {
            medical && has(t, Phrases.NEXT) -> MedRoute(MedRoute.Kind.ANSWER, next(saved, lang) ?: lines.text("med.answer.none", lang))
            medical && has(t, Phrases.WHICH_NOW) -> MedRoute(MedRoute.Kind.ANSWER, whichNow(saved, lang))
            medical && (Phrases.PURPOSE_EN.containsMatchIn(t) || has(t, Phrases.PURPOSE)) -> purposeRoute(saved, named, lang)
            medical && (text.contains('?') || has(t, Phrases.QUESTION)) -> decline(lang)
            else -> MedRoute(MedRoute.Kind.NONE)
        }
    }

    private fun whichNow(saved: List<MedReminder>, lang: String): String {
        if (saved.isEmpty()) return lines.text("med.answer.none", lang)
        val byId = saved.associateBy { it.id }
        val open = doses().filter { it.state.isOpen && it.reminderId in byId }
        if (open.isNotEmpty()) {
            val latest = open.maxOf { it.dueAtMs }
            val now = open.filter { it.dueAtMs == latest }
            return lines.text("med.answer.due", lang, mapOf("label" to labels(now.mapNotNull { byId[it.reminderId] }), "time" to now.first().time))
        }
        return next(saved, lang) ?: lines.text("med.answer.none", lang)
    }

    /** The next scheduled dose after now (open doses are not "next"); null when nothing is scheduled. */
    private fun next(saved: List<MedReminder>, lang: String): String? {
        if (saved.isEmpty()) return null
        val nowMs = clock()
        val next = saved.mapNotNull { r -> ReminderSchedule.nextAfter(r, maxOf(nowMs, r.activatedAtMs), zone())?.let { r to it } }
        if (next.isEmpty()) return null
        val soonest = next.minOf { it.second.epochMs }
        val due = next.filter { it.second.epochMs == soonest }
        val time = MedReminder.hhmm(due.first().second.local.let { it.hour * 60 + it.minute })
        return lines.text("med.answer.next", lang, mapOf("label" to labels(due.map { it.first }), "time" to time))
    }

    /** The reply to a follow-up question, or null when this utterance is not an answer to it. */
    private fun answerFollowUp(
        pending: MedRoute.Pending,
        raw: String,
        t: String,
        saved: List<MedReminder>,
        named: List<MedReminder>,
        open: List<Dose>,
        byId: Map<String, MedReminder>,
        lang: String,
    ): MedRoute? = when (pending.kind) {
        MedRoute.FollowUp.LIST_MORE -> when (ai.saarthi.voice.ControlGrammar.match(raw)) {
            ai.saarthi.voice.ControlGrammar.Command.YES -> list(saved, pending.offset, lang)
            ai.saarthi.voice.ControlGrammar.Command.NO -> MedRoute(MedRoute.Kind.ANSWER, lines.text("med.list.stop", lang))
            else -> null
        }
        MedRoute.FollowUp.WHICH_PURPOSE ->
            named.singleOrNull()?.let { purposeRoute(saved, listOf(it), lang) }
        MedRoute.FollowUp.WHICH_TAKEN ->
            named.singleOrNull()?.takeIf { one -> open.any { it.reminderId == one.id } }?.let { taken(open, t, named, byId, lang) }
    }

    /** Every saved medicine, [LIST_PAGE] at a time; asks before reading the rest. */
    private fun list(saved: List<MedReminder>, offset: Int, lang: String): MedRoute {
        if (saved.isEmpty()) return MedRoute(MedRoute.Kind.ANSWER, lines.text("med.answer.none", lang))
        val ordered = saved.sortedBy { it.times.firstOrNull() ?: 0 }
        val page = ordered.drop(offset).take(LIST_PAGE)
        if (page.isEmpty()) return MedRoute(MedRoute.Kind.ANSWER, lines.text("med.list.stop", lang))
        val parts = mutableListOf<String>()
        if (offset == 0) parts += lines.text("med.list.intro", lang, mapOf("count" to saved.size.toString()))
        page.forEach { r ->
            val times = r.times.joinToString(", ") { MedReminder.hhmm(it) }
            val p = r.purpose?.takeIf { it != Purpose.OTHER }
            parts += if (p != null) {
                lines.text("med.list.item", lang, mapOf("label" to r.label, "purpose" to lines.text("med.purpose.${p.wire}", lang), "times" to times))
            } else {
                lines.text("med.list.item_no_purpose", lang, mapOf("label" to r.label, "times" to times))
            }
        }
        val nextOffset = offset + page.size
        val more = nextOffset < ordered.size
        if (more) parts += lines.text("med.list.more", lang)
        return MedRoute(
            MedRoute.Kind.ANSWER,
            parts.joinToString(" "),
            followUp = if (more) MedRoute.Pending(MedRoute.FollowUp.LIST_MORE, nextOffset) else null,
        )
    }

    /** "Later" for the dose that is waiting now; the engine decides whether one more snooze is allowed. */
    private fun snooze(open: List<Dose>, lang: String): MedRoute {
        val latest = open.maxBy { it.dueAtMs }
        return MedRoute(MedRoute.Kind.SNOOZE, null, doseIds = listOf(latest.id))
    }

    /** A claim about taking it just now, by the speaker; see the class comment. */
    private fun plainClaim(t: String): Boolean {
        if (has(t, Phrases.NOT) || has(t, Phrases.QUESTION) || has(t, Phrases.RULE) || has(t, Phrases.OTHER_TIME) || has(t, Phrases.OTHER_PERSON)) return false
        val englishOnly = has(t, Phrases.TOOK_EN) && !has(t, Phrases.TOOK_TA_HI)
        return !englishOnly || has(t, Phrases.FIRST_PERSON) || words(t) <= CLAIM_WORDS
    }

    private fun words(t: String): Int = t.trim().split(' ').count { it.isNotEmpty() }

    private fun taken(open: List<Dose>, t: String, named: List<MedReminder>, byId: Map<String, MedReminder>, lang: String): MedRoute {
        val purposes = Phrases.PURPOSE_WORDS.filter { (_, terms) -> has(t, terms) }.keys
        val specific = purposes.isNotEmpty() || has(t, Phrases.SPECIFIC)
        val names = named.map { it.id }.toSet() + byId.values.filter { it.purpose in purposes }.map { it.id }
        val fits = when {
            names.isNotEmpty() -> open.filter { it.reminderId in names }
            specific -> emptyList() // she named a medicine that is not the one waiting
            else -> open
        }
        val one = fits.singleOrNull()
            ?: return MedRoute(
                MedRoute.Kind.ANSWER,
                lines.text("med.taken.which", lang, mapOf("labels" to labels(open.sortedBy { it.dueAtMs }.mapNotNull { byId[it.reminderId] }.distinct().reversed()))),
                followUp = MedRoute.Pending(MedRoute.FollowUp.WHICH_TAKEN),
            )
        val label = byId.getValue(one.reminderId).label
        return MedRoute(MedRoute.Kind.TAKEN, lines.text("med.taken.done", lang, mapOf("label" to label)), doseIds = listOf(one.id))
    }

    /** Today's doses only, from the engine's own log: open first, else taken and missed. */
    private fun status(byId: Map<String, MedReminder>, open: List<Dose>, lang: String): String {
        if (open.isNotEmpty()) {
            val latest = open.maxBy { it.dueAtMs }
            return lines.text("med.status.open", lang, mapOf("label" to byId.getValue(latest.reminderId).label, "time" to latest.time))
        }
        val today = java.time.Instant.ofEpochMilli(clock()).atZone(zone()).toLocalDate().toString()
        val todays = doses().filter { it.slot.startsWith(today) && it.reminderId in byId }.sortedBy { it.slot }
        fun items(state: DoseState) = todays.filter { it.state == state }
            .joinToString(", ") { lines.text("med.status.item", lang, mapOf("label" to byId.getValue(it.reminderId).label, "time" to it.time)) }
        val parts = listOfNotNull(
            items(DoseState.TAKEN).takeIf { it.isNotEmpty() }?.let { lines.text("med.status.taken", lang, mapOf("items" to it)) },
            items(DoseState.MISSED).takeIf { it.isNotEmpty() }?.let { lines.text("med.status.missed", lang, mapOf("items" to it)) },
        )
        return if (parts.isEmpty()) lines.text("med.status.nothing", lang) else parts.joinToString(" ")
    }

    private fun purposeRoute(saved: List<MedReminder>, named: List<MedReminder>, lang: String): MedRoute {
        val asksWhich = saved.isNotEmpty() && (named.singleOrNull() ?: saved.singleOrNull()) == null
        return MedRoute(
            MedRoute.Kind.ANSWER,
            purpose(saved, named, lang),
            followUp = if (asksWhich) MedRoute.Pending(MedRoute.FollowUp.WHICH_PURPOSE) else null,
        )
    }

    private fun purpose(saved: List<MedReminder>, named: List<MedReminder>, lang: String): String {
        val target = named.singleOrNull() ?: saved.singleOrNull()
        return when {
            saved.isEmpty() -> lines.text("med.answer.none", lang)
            target == null -> lines.text("med.answer.which", lang, mapOf("labels" to labels(named.ifEmpty { saved })))
            target.purpose == null || target.purpose == Purpose.OTHER ->
                lines.text("med.answer.purpose_unknown", lang, mapOf("label" to target.label))
            else -> lines.text(
                "med.answer.purpose",
                lang,
                mapOf("label" to target.label, "purpose" to lines.text("med.purpose.${target.purpose.wire}", lang)),
            )
        }
    }

    private fun decline(lang: String): MedRoute {
        val family = family()
        return if (family != null) {
            MedRoute(MedRoute.Kind.DECLINE, lines.text("med.decline", lang, mapOf("family" to family)), offerFamily = true, family = family)
        } else {
            MedRoute(MedRoute.Kind.DECLINE, lines.text("med.decline.no_family", lang))
        }
    }

    private fun family(): String? = familyName()?.trim()?.takeIf { it.isNotEmpty() }

    private fun labels(list: List<MedReminder>): String = list.joinToString(", ") { it.label }

    private companion object {
        /** "did I take it?" without a medicine word is answered only when this short. */
        const val SHORT_WORDS = 4

        /** An English "taken" with no "I" counts only this short ("taken", "already taken"). */
        const val CLAIM_WORDS = 2

        /** "Tell me all my medicines" reads this many, then asks before the rest. */
        const val LIST_PAGE = 5
    }

    /** A term ending in "~" matches as a word start (inflected Indic stems); others as whole words. */
    private fun has(t: String, terms: List<String>): Boolean = terms.any { term ->
        if (term.endsWith("~")) t.contains(" " + term.dropLast(1)) else t.contains(" $term ")
    }

    /** Tamil, Hindi, Kannada, Telugu and Malayalam cues below: NEEDS NATIVE REVIEW. */
    private object Phrases {
        private fun n(vararg terms: String): List<String> = terms.map { term ->
            val stem = term.endsWith("~")
            RedFlagRules.normalize(term.removeSuffix("~")) + if (stem) "~" else ""
        }

        /** Setting up or talking about reminders goes to the normal flows, not to answers. */
        val SETUP = n(
            "remind~", "alarm~", "set a~", "add a~", "நினைவூட்ட~", "ரிமைண்ட~", "அலாரம்~",
            "याद दिला~", "रिमाइंड~", "अलार्म~", "yaad dila~", "ninaivoot~",
            "ನೆನಪಿಸ~", "ರಿಮೈಂಡ~", "ಅಲಾರಂ~", "గుర్తు చేయ~", "గుర్తుచేయ~", "రిమైండ~", "అలారం~",
            "ഓർമ്മിപ്പിക്ക~", "റിമൈൻഡ~", "അലാറം~",
        )

        val MEDICAL = n(
            "medicine~", "medication~", "tablet~", "pill~", "dose~", "dosage~", "capsule~", "syrup~", "injection~", "insulin~",
            "side effect~", "bp", "blood pressure", "sugar", "diabetes", "cholesterol~", "thyroid~", "fever~", "cough~",
            "pain", "headache~", "vomit~", "paracetamol~", "dolo~", "crocin~", "metformin~", "antibiotic~", "doctor~",
            "மருந்து~", "மாத்திரை~", "ஊசி~", "காய்ச்சல்~", "இருமல்~", "வலி~", "சர்க்கரை~", "சுகர்~", "பிபி~", "டோஸ்~", "டாக்டர்~",
            "maathirai~", "mathirai~", "marundhu~", "marunthu~", "kaichal~", "irumal~", "sakkarai~", "oosi~",
            "दवा~", "दवाई~", "गोली~", "गोलियां~", "खुराक~", "डोज~", "इंजेक्शन~", "बुखार~", "खांसी~", "दर्द~", "शुगर~", "बीपी~", "डॉक्टर~",
            "dawa~", "dawai~", "davai~", "goli~", "bukhar~", "khansi~", "dard~",
            "ಔಷಧಿ~", "ಔಷಧ~", "ಮಾತ್ರೆ~", "ಗುಳಿಗೆ~", "ಇಂಜೆಕ್ಷನ್~", "ಜ್ವರ~", "ಕೆಮ್ಮು~", "ನೋವು~", "ಶುಗರ್~", "ಬಿಪಿ~", "ಡಾಕ್ಟರ್~",
            "aushadhi~", "maatre~", "matre~",
            "మందు~", "మందుల~", "మాత్ర~", "టాబ్లెట్~", "ఇంజెక్షన్~", "జ్వరం~", "దగ్గు~", "నొప్పి~", "షుగర్~", "బీపీ~", "డాక్టర్~",
            "mandu~", "maatra~",
            "മരുന്ന~", "ഗുളിക~", "ഇഞ്ചക്ഷൻ~", "പനി~", "ചുമ~", "വേദന~", "ഷുഗർ~", "ബിപി~", "ഡോക്ടർ~",
            "marunnu~", "gulika~",
        )

        val WHICH_NOW = n(
            "which tablet~", "which medicine~", "which pill~", "which one now", "what medicine now", "what tablet now",
            "what should i take now", "medicine now", "tablet now", "any medicine now", "time for my medicine~", "time for medicine~",
            "எந்த மாத்திரை~", "எந்த மருந்து~", "இப்போ என்ன மாத்திரை~", "இப்ப என்ன மாத்திரை~", "இப்போ என்ன மருந்து~", "மாத்திரை எப்போ~", "மருந்து எப்போ~",
            "endha maathirai~", "entha mathirai~", "enna maathirai~", "enna mathirai~", "mathirai eppo~", "maathirai eppo~",
            "कौन सी दवा~", "कौनसी दवा~", "कौन सी गोली~", "कौनसी गोली~", "दवा कब~", "दवाई कब~", "गोली कब~",
            "kaun si dawa~", "kaunsi dawa~", "kaun si goli~", "dawai kab~", "dawa kab~",
            "ಯಾವ ಮಾತ್ರೆ~", "ಯಾವ ಔಷಧಿ~", "ಈಗ ಯಾವ ಮಾತ್ರೆ~", "ಮಾತ್ರೆ ಯಾವಾಗ~", "ಔಷಧಿ ಯಾವಾಗ~", "yaava maatre~",
            "ఏ మందు~", "ఏ మాత్ర~", "ఇప్పుడు ఏ మందు~", "మందు ఎప్పుడు~", "మాత్ర ఎప్పుడు~",
            "ഏത് മരുന്ന~", "ഏത് ഗുളിക~", "ഇപ്പോൾ ഏത് മരുന്ന~", "മരുന്ന് എപ്പോൾ~", "ഗുളിക എപ്പോൾ~",
        )

        /** "Tell me all my medicines." */
        val LIST_ALL = n(
            "all my medicine~", "all my tablet~", "all medicine~", "all the medicine~", "list my medicine~", "list of medicine~",
            "list of my medicine~", "what are my medicine~", "tell me my medicine~", "which medicines do i take", "my medicines",
            "எல்லா மருந்து~", "எல்லா மாத்திரை~", "என் மருந்துகள்", "ella marundhu~", "ella marunthu~", "ella maathirai~", "ella mathirai~",
            "सारी दवा~", "सब दवा~", "मेरी दवाइयां", "मेरी दवाइयाँ", "मेरी दवाएं", "मेरी दवाएँ", "saari dawa~", "sab dawa~", "meri dawaiyan",
            "ಎಲ್ಲಾ ಔಷಧಿ~", "ಎಲ್ಲಾ ಮಾತ್ರೆ~", "ನನ್ನ ಔಷಧಿಗಳು", "ella aushadhi~",
            "అన్ని మందుల~", "అన్ని మందులు", "నా మందులు", "anni mandulu",
            "എല്ലാ മരുന്ന~", "എന്റെ മരുന്നുകൾ", "ella marunnu~",
        )

        /** "When is my next medicine?" */
        val NEXT = n(
            "next medicine~", "next tablet~", "next dose~", "next pill~", "when is my next~",
            "அடுத்த மாத்திரை~", "அடுத்த மருந்து~", "adutha maathirai~", "adutha mathirai~", "adutha marundhu~",
            "अगली दवा~", "अगली गोली~", "agli dawa~", "agli goli~",
            "ಮುಂದಿನ ಮಾತ್ರೆ~", "ಮುಂದಿನ ಔಷಧಿ~", "తదుపరి మందు~", "తర్వాతి మందు~", "അടുത്ത മരുന്ന~", "അടുത്ത ഗുളിക~",
        )

        /** "Later" / "remind me later" while a dose waits: snooze through the engine. */
        val SNOOZE = n(
            "later", "remind me later", "after some time", "in a while", "in some time", "snooze",
            "அப்புறம்", "பிறகு", "aprom", "appuram", "apparam", "piragu",
            "बाद में", "थोड़ी देर", "baad mein", "baad me", "thodi der",
            "ಆಮೇಲೆ", "ನಂತರ", "amele", "తర్వాత", "తరువాత", "tarvata", "പിന്നെ", "പിന്നീട്", "pinne",
        )

        val PURPOSE = n(
            "use of~", "why do i take~", "why am i taking~", "what does it do", "what is it for",
            "எதுக்கு~", "எதற்கு~", "எதுக்காக~", "ethukku~", "edhukku~", "ethuku~", "yethukku~",
            "किस लिए~", "किसलिए~", "किस काम~", "kis liye~", "kisliye~", "kis kaam~",
            "ಯಾವುದಕ್ಕೆ~", "ಯಾತಕ್ಕೆ~", "yaavudakke~", "దేనికి~", "deniki~", "dheniki~", "എന്തിന~", "enthina~",
        )

        /** "I took it" in English. Whole words only, so "take" never matches. */
        val TOOK_EN = n("took", "taken", "did take", "i had my medicine", "i had my tablet")

        /**
         * Tamil, Kannada and Telugu verbs here are first person by their ending; Hindi and
         * Malayalam forms carry no person, so they rely on OTHER_PERSON.
         */
        val TOOK_TA_HI = n(
            "சாப்பிட்டேன்", "சாப்டேன்", "சாப்பிட்டுட்டேன்", "சாப்டுட்டேன்", "போட்டுட்டேன்", "போட்டேன்", "எடுத்துட்டேன்", "எடுத்தேன்",
            "saapten", "saapitten", "sapten", "saaptuten", "saapttuten", "pottuten", "pottutten", "potten", "eduthuten", "eduthen",
            "ले ली", "ले लिया", "खा ली", "खा लिया", "le li", "le liya", "kha li", "kha liya",
            "ತೆಗೆದುಕೊಂಡೆ", "ತಗೊಂಡೆ", "ತಿಂದೆ", "tegedukonde", "tagonde",
            "వేసుకున్నాను", "వేసుకున్నా", "తీసుకున్నాను", "తీసుకున్నా", "vesukunnanu", "vesukunna", "teesukunnanu",
            "കഴിച്ചു", "കഴിച്ചിട്ടുണ്ട്", "kazhichu",
        )

        val TOOK = TOOK_EN + TOOK_TA_HI

        /** Any form of "take", for the another/double-dose guard. */
        val TAKE_VERB = n(
            "take~", "தின்ன~", "சாப்பிட~", "சாப்ட~", "எடுக்க~", "போட~", "saapd~", "saapid~", "edukk~",
            "लूं", "लू", "ले सकत~", "लेनी", "लेना", "खा सकत~", "lu", "loon", "le sakt~", "kha sakt~",
            "ತೆಗೆದುಕೊಳ್ಳ~", "ತಗೋ~", "ತಿನ್ನ~", "tago~", "వేసుకో~", "తీసుకో~", "vesuko~", "കഴിക്ക~", "kazhikk~",
        )

        /** Another, again, double: a dose-amount question, always declined. */
        val ANOTHER = n(
            "another", "again", "one more", "extra", "double", "twice", "second dose", "too many", "two more",
            "இன்னொரு~", "மறுபடி~", "மறுபடியும்", "ரெண்டு~", "இரண்டு~", "innoru~", "marupadi~", "rendu~",
            "एक और", "दोबारा", "फिर से", "दूसरी", "दो गोली~", "ek aur", "dobara", "phir se", "doosri", "dusri",
            "ಇನ್ನೊಂದು~", "ಮತ್ತೆ", "ಎರಡು~", "innondu~", "ఇంకొకటి~", "ఇంకో~", "మళ్ళీ", "రెండు~", "inko~",
            "ഒന്നുകൂടി~", "വീണ്ടും", "രണ്ട~", "onnukoodi~",
        )

        /** A rule or a general statement, not her own act. */
        val RULE = n("should", "must", "be", "is", "are", "was", "were", "will", "would", "can", "could", "every", "daily", "times", "after", "before")

        /** Another time than now. */
        val OTHER_TIME = n(
            "yesterday", "earlier", "ago", "last", "morning", "afternoon", "evening", "night", "tonight",
            "நேத்து", "நேற்று", "nethu", "netru", "காலை~", "kaalai~", "மதியம்~", "madhiyam~", "ராத்திரி~", "raathiri~", "இரவு~", "iravu~",
            "முன்னாடி~", "munnadi~", "முன்பு", "munbu",
            "कल", "kal", "सुबह", "subah", "दोपहर", "dopahar", "शाम", "shaam", "sham", "रात", "raat", "पहले", "pehle", "pahle",
            "ನಿನ್ನೆ", "ninne", "ಬೆಳಿಗ್ಗೆ~", "beligge~", "ಮಧ್ಯಾಹ್ನ~", "ಸಂಜೆ~", "ರಾತ್ರಿ~", "ಮುಂಚೆ~",
            "నిన్న", "ninna", "ఉదయం~", "పొద్దున~", "podduna~", "మధ్యాహ్నం~", "సాయంత్రం~", "రాత్రి~", "ముందు~",
            "ഇന്നലെ", "innale", "രാവിലെ~", "raavile~", "ഉച്ച~", "വൈകുന്നേരം~", "രാത്രി~", "നേരത്തെ~",
        )

        /** Somebody else took it. */
        val OTHER_PERSON = n(
            "he", "she", "they", "उसने", "usne", "उन्होंने", "unhone", "unhonne",
            "ಅವನು", "ಅವಳು", "ಅವರು", "అతను", "ఆమె", "వాళ్ళు", "അവൻ", "അവൾ", "അവർ", "അദ്ദേഹം", "avan", "aval",
        )

        val FIRST_PERSON = n("i", "ive", "im", "already", "yes", "just")

        /** A medicine named by kind; mapped to the purpose the family saved. */
        val PURPOSE_WORDS: Map<Purpose, List<String>> = mapOf(
            Purpose.BP to n("bp", "blood pressure", "பிபி~", "बीपी", "ಬಿಪಿ~", "ರಕ್ತದೊತ್ತಡ~", "బీపీ~", "ബിപി~"),
            Purpose.SUGAR to n(
                "sugar", "diabetes", "metformin~", "insulin~", "சர்க்கரை~", "சுகர்~", "sakkarai~", "शुगर",
                "ಶುಗರ್~", "ಸಕ್ಕರೆ~", "షుగర్~", "మధుమేహ~", "ഷുഗർ~", "പ്രമേഹ~",
            ),
            Purpose.THYROID to n("thyroid~", "தைராய்டு~", "थायराइड~", "ಥೈರಾಯ್ಡ್~", "థైరాయిడ్~", "തൈറോയ്ഡ്~"),
            Purpose.HEART to n("heart", "இதய~", "दिल", "ಹೃದಯ~", "గుండె~", "ഹൃദയ~"),
        )

        /** A specific medicine that is not a saved label or purpose word. */
        val SPECIFIC = n("paracetamol~", "dolo~", "crocin~", "antibiotic~", "syrup~", "injection~", "cholesterol~", "ஊசி~", "oosi~", "इंजेक्शन~", "ಇಂಜೆಕ್ಷನ್~", "ఇంజెక్షన్~", "ഇഞ്ചക്ഷൻ~")

        /** "Did I take it?" */
        val DID_TAKE = n(
            "did i take", "have i taken", "did i have my", "had i taken", "did i already take",
            "சாப்பிட்டேனா", "சாப்டேனா", "போட்டேனா", "எடுத்தேனா", "saaptena", "saapittena", "pottena", "eduthena",
            "ली क्या", "लिया क्या", "ली या नहीं", "li kya", "liya kya", "li ya nahi",
            "ತೆಗೆದುಕೊಂಡೆನಾ", "ತಗೊಂಡ್ನಾ", "tagondna", "వేసుకున్నానా", "తీసుకున్నానా", "vesukunnana", "കഴിച്ചോ", "kazhicho",
        )

        /** Turns a "took" sentence into a question. A bare "did" is a claim ("I did take it"). */
        val ASK = n("have i", "has it", "क्या~", "kya~")

        /** Negation or forgetting next to "took": never mark taken. Apostrophes are already gone. */
        val NOT = n(
            "not", "no", "nor", "never", "yet", "didnt", "did not", "havent", "hadnt", "hasnt", "wasnt", "isnt", "werent", "dont", "cant", "cannot",
            "forgot~", "forget~", "இன்னும்", "innum",
            "இல்ல~", "illa~", "மறந்து~", "marand~", "maranth~",
            "नहीं", "नही", "nahi~", "nahin", "भूल~", "bhool~", "bhul~",
            "ಇಲ್ಲ~", "ಮರೆತ~", "ಇನ್ನೂ", "innu", "లేదు", "ledu", "మర్చిపో~", "ఇంకా", "inka",
            "ഇല്ല~", "മറന്ന~", "ഇതുവരെ",
        )

        /** "what is <x> for" in English. */
        val PURPOSE_EN = Regex("""\bwhat (is|are|s) (.+ )?for\s*$""")

        val QUESTION = n(
            "what", "why", "how", "when", "which", "can i", "could i", "should i", "is it", "safe", "ok to", "okay to", "how much", "how many",
            "என்ன~", "ஏன்~", "எப்படி~", "எப்போ~", "எவ்வளவு~", "சாப்பிடலாம~", "எடுக்கலாம~", "போடலாம~",
            "enna~", "yen", "eppadi~", "eppo~", "evlo~", "evvalavu~", "saapdalama~", "saapidalama~", "edukkalama~",
            "क्या~", "क्यों~", "कैसे~", "कितनी~", "कितना~", "कब~", "सकते~", "सकता~", "सकती~",
            "kya~", "kyun~", "kaise~", "kitni~", "kitna~", "kab~", "sakte~", "sakta~", "sakti~",
            "ಏನು~", "ಯಾಕೆ~", "ಹೇಗೆ~", "ಯಾವಾಗ~", "ಎಷ್ಟು~", "ತೆಗೆದುಕೊಳ್ಳಬಹುದಾ~", "ತಿನ್ನಬಹುದಾ~",
            "ఏమిటి~", "ఎందుకు~", "ఎలా~", "ఎప్పుడు~", "ఎంత~", "వేసుకోవచ్చా~", "తీసుకోవచ్చా~",
            "എന്ത~", "എങ്ങനെ~", "എപ്പോൾ~", "എത്ര~", "കഴിക്കാമോ~",
        )
    }
}
