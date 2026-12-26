"""Does the page show what was searched for? Used by Action and Guide before a search is "done".

The words in the search box prove only that they were typed. What counts is a result that names the
thing: all of its words (exact), some of them (similar), none (unrelated), or a page that says it
found nothing.
"""
from __future__ import annotations

import re
from typing import Literal, NamedTuple

from app.agent.schemas import Element, ScreenSnapshot

_VERB = r"(?:search(?: for)?|find(?: me)?|look (?:up|for)|show(?: me)?|browse(?: for)?)"
_REQUEST = re.compile(
    rf"(?:.*\b(?:and|then|do|please|can you|could you|,)\s+)?{_VERB} (?:the |some |a |an )?"
    r"(?P<q>.+?)", re.IGNORECASE)
# A place at the end ("... on Zepto") is an app only when it is written as a name.
_APP_AT_END = re.compile(
    r"\s+(?:(?:on|in|using|from) (?:the )?[A-Z][\w'&. ]*|(?:on|using) (?:the )?\w+(?: app)?)$")
# "... and open the first one": the results are only on the way.
_GOES_ON = re.compile(
    r",?\s+(?:and|then)\s+(?:then\s+)?(?:open|play|read|add|tap|choose|select|start|watch|show|tell|"
    r"save|share|filter|sort|scroll|go)\b.*$", re.IGNORECASE)
_NOT_A_SEARCH = re.compile(
    r"^(?:my|our|this|that|how|where|what|when|me|it|out)\b|\b(?:settings?|notifications?|history)$",
    re.IGNORECASE)
_LIMIT = re.compile(r"\b(?:under|below|less than|within|above|over|up to|around)\s+(?:rs\.?|₹)?\s*[\d,]+k?\b.*$",
                    re.IGNORECASE)
_SMALL = frozenset(["the", "a", "an", "for", "of", "and", "with", "to", "in", "on", "by", "or", "some", "any", "me", "about"])
_NOTHING = re.compile(
    r"\b(?:no|0|zero) (?:\w+ ){0,2}?(?:results?|matches|items|products|jobs|videos)\b(?! for you)"
    r"|\bnothing (?:found|here|matched)\b|\b(?:could(?:n['’]t| not)|can(?:['’]t|not)|did(?:n['’]t| not)) "
    r"(?:find|match)\b|\bno (?:\w+ )?found\b", re.IGNORECASE)
_ABOUT_THE_WORDS = re.compile(
    r"\b(?:results? for|search(?:ed)? (?:instead )?for|did you mean|show all results)\b", re.IGNORECASE)
_HEADER = 0.13  # share of the screen height with the app's bar and its search box
_ENDING = re.compile(r"(?:es|s)$")


class Found(NamedTuple):
    kind: Literal["exact", "similar", "unrelated", "none"]
    missing: tuple[str, ...] = ()  # words of the request that no result names
    results: int = 0


def search_subject(goal: str) -> str | None:
    """"table lamp" in "Search for a table lamp on Myntra"; None when the goal is no search."""
    text = " ".join(goal.split()).strip(" .?!")
    text = _APP_AT_END.sub("", _GOES_ON.sub("", text))
    found = _REQUEST.fullmatch(text)
    subject = found.group("q").strip(" \"'") if found else ""
    return subject if subject and not _NOT_A_SEARCH.search(subject) else None


def goes_past_results(goal: str) -> bool:
    return search_subject(goal) is not None and _GOES_ON.search(goal) is not None


def _stem(word: str) -> str:
    return _ENDING.sub("", word) if len(word) > 3 and not any(c.isdigit() for c in word) else word


def _words(text: str) -> list[str]:
    joined = re.sub(r"(?<=\w)[-'’](?=\w)", "", text.casefold())
    return [_stem(w) for w in re.findall(r"[^\W_]+", joined) if w not in _SMALL]


def _subject_words(subject: str) -> list[str]:
    return _words(_LIMIT.sub("", subject)) or _words(subject)


def _names(word: str, text: str, words: set[str]) -> bool:
    """"5" and "kg" are both in "5kg"; "9000" is not in "₹9,000" or in "19000"."""
    if word.isdigit():
        return re.search(rf"(?<![\d,.]){word}(?!\d|[,.]\d)", text) is not None
    if word in words or any(w.startswith(word) and len(word) >= 4 for w in words):
        return True
    return re.search(rf"(?<=\d){re.escape(word)}\b", text) is not None


def _label(el: Element) -> str:
    return " ".join(f"{el.text or ''} {el.desc or ''}".split())


def is_echo(el: Element, snap: ScreenSnapshot, subject: str) -> bool:
    """The search words themselves: in the box, in the header, or in "Results for ..."."""
    if el.role.value == "edit_text":
        return True
    label = _label(el)
    if _ABOUT_THE_WORDS.search(label):
        return True
    asked, said = set(_subject_words(subject)), set(_words(label))
    if not said or not said <= asked:
        return False
    top, bottom = el.bounds_norm[1], el.bounds_norm[3]
    if bottom <= _HEADER or snap.keyboard_visible:
        return True
    middle = (top + bottom) / 2
    return any(e.visible and e is not el and _ABOUT_THE_WORDS.search(_label(e))
               and e.bounds_norm[1] <= middle <= e.bounds_norm[3] for e in snap.elements)


def _results(subject: str, snap: ScreenSnapshot) -> list[str]:
    """One text for each result: a card's own words and the words inside it belong together."""
    cards: dict[str, list[str]] = {}
    for e in snap.elements:
        if e.visible and _label(e) and not is_echo(e, snap, subject) and e.bounds_norm[3] > _HEADER:
            cards.setdefault(e.clickable_ancestor_id or e.id, []).append(_label(e))
    return [" ".join(parts) for parts in cards.values()]


def classify(subject: str, snap: ScreenSnapshot) -> Found:
    asked = _subject_words(subject)
    results = _results(subject, snap)
    named = [{w for w in asked if _names(w, r.casefold(), set(_words(r)))}
             for r in results if not _NOTHING.search(r)]
    best = max(named, key=len, default=set())
    if asked and len(best) == len(set(asked)):
        return Found("exact", (), len(results))
    seen = set().union(*named)
    missing = tuple(dict.fromkeys(w for w in asked if w not in seen))
    if any(_NOTHING.search(r) for r in results):
        return Found("none", missing, len(results))
    return Found("similar" if best else "unrelated", missing, len(results))


def surely_missing(found: Found) -> bool:
    """A model number that no result has: these are other products, whatever they are called."""
    return any(any(c.isdigit() for c in w) for w in found.missing)


def spoken_words(subject: str, words: tuple[str, ...]) -> str:
    """[words] as the user wrote them, for the model and the user to read."""
    said = [w for w in subject.split() if set(_words(w)) & set(words)]
    return " ".join(said) or subject


def loses_the_words(goal: str, typed: str) -> bool:
    """Is something else being searched for than the user asked?"""
    subject = search_subject(goal)
    if subject is None or not subject.isascii() or not typed.isascii():
        return False
    asked, got = _subject_words(subject), set(_words(typed))
    kept = [w for w in asked if _names(w, typed.casefold(), got)]
    numbers = [w for w in asked if any(c.isdigit() for c in w)]
    return any(w not in kept for w in numbers) or len(kept) * 2 < len(asked)
