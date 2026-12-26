"""Is the whole request a call for help? Checked before any model call.

"Call 108", "I have chest pain" and "ஆம்புலன்ஸ் கூப்பிடு" are; "open Firefox", "call 9811234567" and
"message ravi about the police exam" are not. A request to send, search, play or open something is
that request, whatever words it holds.
Kannada, Telugu and Malayalam words: NEEDS NATIVE REVIEW.
"""
from __future__ import annotations

import re
import unicodedata

_POLITE = re.compile(
    r"^(?:(?:please|hey|hi|hello|saarthi|sarathi|oh|god|quick|quickly|somebody|someone please|"
    r"can you|could you|how do i|how can i|how to) )+")

# The request is to do something else with these words.
_OTHER_TASK = re.compile(
    r"^(?:open|play|watch|search|find|look|google|show|set|send|message|text|whatsapp|tell|ask|"
    r"write|draft|compose|email|remind|add|create|make|turn|switch|calculate|book|order|read|"
    r"install|uninstall|download|change|what|who|when|why|which|where|is|are|does|did)\b"
    r"|\b(?:song|songs|movie|video|videos|game|exam|news|film|settings?|alerts?|reminder)\b"
    r"|அனுப்ப|மெசேஜ்|பாட்டு|படம்|வீடியோ|தேடு|தேர்வு|भेज|मैसेज|गाना|गाने|फिल्म|वीडियो|खोज"
    r"|ಕಳುಹಿಸ|ಹಾಡು|ಹುಡುಕ|పంపు|పంపించ|పాట|వెతుకు|അയക്ക|പാട്ട്|തിരയ"
    r"|\b(?:anuppu|paattu|padam|bhejo|gaana|khojo)\b")

_LINE = r"(?:112|108|100|101|102|911)"
_HELPER = (
    r"(?:ambulance|police|cops|fire (?:brigade|engine|service|department|station|truck)|"
    rf"emergency(?: (?:number|services?|help|line))?|{_LINE})")
_REST = r"(?: (?:now|please|immediately|quickly|quick|fast|right now|for me|for us|here|emergency|help|station|number|" \
        rf"on|at|to|come|{_LINE}|" + _HELPER + r"|for (?:my|him|her|the) ?\w*))*"

_ENGLISH = tuple(re.compile(p) for p in (
    rf"(?:call|dial|ring|phone|get|bring|send for|contact|need|i need|we need|i want|call for)"
    rf"(?: (?:me|us|up))?(?: (?:an?|the|to call|for))*(?: \w+)? {_HELPER}{_REST}",
    rf"{_HELPER}{_REST}",
    r"(?:it is|it's|its|this is|there is|i have) (?:an? )?emergency\b.*",
    r"(?:help ?){2,}.*|(?:please )?save me(?: .*)?|i need help (?:now|fast|quickly|immediately)",
))
_SOMEONE = (
    r"(?:i|we|he|she|they|someone|somebody|(?:my|our|the) (?:\w+ )?(?:husband|wife|son|daughter|"
    r"mother|father|mom|mum|dad|amma|appa|brother|sister|friend|child|baby|grand\w+|neighbou?r|"
    r"maid|uncle|aunty?))")
# Said in a sentence of the user's own: something is happening to a person or the house now.
_HAPPENING = re.compile(
    rf"\b{_SOMEONE}(?:'ve|'m|'s)?(?: (?:have|has|had|am|is|are|just|think i|think|be|been|having|a|"
    r"an|bad|severe|sudden|got|getting|feel|feeling|there is|i am|i'm))* "
    r"(?:chest pain|pain in (?:my|his|her|the) chest|heart attack|stroke|unconscious|"
    r"not breathing|bleeding|fainted|collapsed|choking|fits|seizure|drowning|"
    r"fallen(?! (?:in|for|asleep|behind|silent|sick))|fell(?: down| and| from| off| in the)|"
    r"(?:can't|cannot|can not|cant|unable to|couldn't) (?:breathe|get up)|swallowed poison|"
    r"been (?:robbed|attacked|hit by))\b"
    r"|\b(?:my )?chest (?:hurts|is hurting|is paining|pain)\b"
    r"|\bheart attack\b.*\b(?:help|ambulance)\b|\bhelp\b.*\b(?:heart attack|chest pain|fallen(?! in))\b"
    r"|\b(?:house|home|kitchen|room|building|flat|shop|stove|car|cylinder) (?:is |has )?"
    r"(?:on fire|burning|caught fire)\b"
    r"|\b(?:there is|there's|theres) (?:a |an )?(?:fire|gas leak|thief|robber|intruder)\b"
    r"|\b(?:breaking|broke|broken) into my (?:house|home|flat)\b")

_HELPER_LOCAL = (
    rf"(?:ambulance|police|emergency|(?<!\d){_LINE}(?!\d)|ஆம்புலன்ஸ்|ஆம்புலன்ச|ஆம்புலன்ஸ|போலீஸ்|போலீஸ|காவல்துறை|"
    r"தீயணைப்பு|एम्बुलेंस|एंबुलेंस|ऐम्बुलेंस|पुलिस|दमकल|ಆಂಬ್ಯುಲೆನ್ಸ್|ಆಂಬುಲೆನ್ಸ್|ಪೊಲೀಸ|ಅಗ್ನಿಶಾಮಕ|"
    r"అంబులెన్స్|పోలీస|అగ్నిమాపక|ആംബുലൻസ്|പോലീസ|ഫയർഫോഴ്സ്)")
_CALL_LOCAL = (
    r"(?:கூப்பிடு|கூப்பிட|அழை|கால்|போன்|வேணும்|வேண்டும்|வரச்|बुला|कॉल|फोन|फ़ोन|चाहिए|ಕರೆ|ಫೋನ್|ಬೇಕು|"
    r"పిలవ|పిలువు|కాల్|ఫోన్|కావాలి|വിളി|വേണം|"
    r"\b(?:koo?ppidu\w*|kupidu\w*|azhai\w*|venum|pannu\w*|bulao|bulaiye|bulaao|karo|chahiye|kare|kareyiri|"
    r"beku|pilavandi|piluvu|kavali|cheyyandi|vilikk\w*|venam)\b)")
_CALLS_LOCAL = re.compile(f"{_HELPER_LOCAL}.*{_CALL_LOCAL}|{_CALL_LOCAL}.*{_HELPER_LOCAL}")
_MAX_CALL_WORDS = 7

_HAPPENING_LOCAL = re.compile(
    # Tamil
    r"விழுந்து(?:ட்ட|விட்ட)|(?:நெஞ்சு|மார்பு) ?வலி|நெஞ்சு.{0,8}வலிக்|மூச்சு.{0,12}(?:முடிய|திணற|வரல|வரவில்லை)|"
    r"மயங்கி|மாரடைப்பு|காப்பாத்து|காப்பாற்று|தீ ?(?:பிடி|பற்றி|விபத்து)|இரத்தம் (?:வருது|கொட்டுது)|"
    r"\b(?:vizhunthu?tt\w*|vizhundh?u?tt?\w*|viluntht?u?t\w*)\b|\bnenju ?va?li\w*|"
    r"\bmoochu\b.*\b(?:mudiyala|mudiyavillai|varala)\b|\b(?:kaapath?u\w*|kaapaathu\w*|kapathu\w*)\b|"
    r"\bmaaradaippu\b|\bthee pudichi\w*|"
    # Hindi
    r"गिर (?:गया|गई|गयी|पड़|गए)|(?:सीने|छाती) (?:में|मे).{0,12}दर्द|(?:सांस|साँस).{0,8}(?:नहीं|नही)|बेहोश|"
    r"दिल का दौरा|हार्ट अटैक|बचाओ|बचाइए|आग लग|खून बह|"
    r"\b(?:main|mai|mein) gir ga?(?:ya|yi|i)\b|\bseene (?:mein|me) (?:bahut )?dard\b|"
    r"\bsaa?ns nahi\w*|\bbachao\b|\baag lag\b|\bbehosh\b|"
    # Kannada
    r"ಬಿದ್ದಿದ್ದೇ|ಬಿದ್ದು ?ಬಿಟ್ಟ|ಬಿದ್ದೆ|ಎದೆ ?ನೋವ|ಉಸಿರ.{0,14}(?:ಆಗುತ್ತಿಲ್ಲ|ಆಗ್ತಿಲ್ಲ|ಬರುತ್ತಿಲ್ಲ)|ಹೃದಯಾಘಾತ|ಪ್ರಜ್ಞೆ ತಪ್ಪ|"
    r"ಕಾಪಾಡಿ|ಬೆಂಕಿ (?:ಬಿದ್ದ|ಹತ್ತ)|\bede novu\b|\bkaapaadi\b|\bnaanu bidd\w+|"
    # Telugu
    r"పడిపోయా|(?:ఛాతీ|ఛాతి|గుండె).{0,6}నొప్పి|ఊపిరి.{0,8}(?:లేదు|లేద|ఆడట్లే)|గుండెపోటు|స్పృహ (?:తప్పి|లేదు)|కాపాడండి|"
    r"కాపాడు|మంటలు|నిప్పు అంటు|\bpadipoya\w*|\bgunde noppi\b|\bkaapaadandi\b|"
    # Malayalam
    r"(?:ഞാൻ|അമ്മ|അച്ഛൻ).{0,10}വീണു|നെഞ്ചു ?വേദന|ശ്വാസം.{0,10}(?:കിട്ടുന്നില്ല|മുട്ട|ഇല്ല)|ഹൃദയാഘാതം|ബോധം (?:പോയി|ഇല്ല)|"
    r"രക്ഷിക്ക|തീ ?പിടിച്ച|\bnjan veenu\b|\bnenju ?vedana\b|\brakshikk\w+")


def _plain(text: str) -> str:
    folded = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    kept = "".join(c if c.isalnum() or c in "'+" or unicodedata.category(c).startswith(("M", "Cf"))
                   else " " for c in folded)
    return " ".join(kept.split())


def is_emergency(text: str | None) -> bool:
    said = _plain(text or "")
    if not said:
        return False
    bare = _POLITE.sub("", said)
    if _OTHER_TASK.search(bare):
        return False
    if any(p.fullmatch(bare) for p in _ENGLISH) or _HAPPENING.search(said):
        return True
    if _HAPPENING_LOCAL.search(said):
        return True
    return len(said.split()) <= _MAX_CALL_WORDS and _CALLS_LOCAL.search(said) is not None
