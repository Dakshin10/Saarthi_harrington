"""Does a saved contact name fit the name the user said?

People say a first name or a relation ("Nihil", "my grandson"); the phone has "Nihil Mukkesh" or
"Grandson F Nihil". Every word the user said must be a whole word of the saved name. One wrong
letter is allowed in longer words, because speech recognition writes "Nikhil" for "Nihil". The phone
applies the same rule (PersonWords.kt) before it shows a name to the server.
"""
from __future__ import annotations

import re
import unicodedata

_OWN = re.compile(r"^(?:my|the|our)\s+", re.IGNORECASE)
MIN_WORD = 3
_MIN_FUZZY = 5
_QUOTE = re.compile(r"[\"“”‘]|(?<!\w)'")  # "No results found for 'Nihal'" is not a person
_SEVERAL = re.compile(r"[,&]|\band\b", re.IGNORECASE)  # a list of people, never one person


def spoken_name(who: str) -> str:
    """"my grandson" -> "grandson"."""
    return _OWN.sub("", who.strip()).strip(" .!?")


def _words(text: str) -> list[str]:
    folded = unicodedata.normalize("NFC", text).casefold()
    return "".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " "
                   for c in folded).split()


def _one_letter_apart(a: str, b: str) -> bool:
    """True when one letter was added, dropped or changed."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    start = 0
    while start < min(len(a), len(b)) and a[start] == b[start]:
        start += 1
    if len(a) == len(b):
        return a[start + 1:] == b[start + 1:]
    short, long = sorted((a, b), key=len)
    return short[start:] == long[start + 1:]


def _same_word(said: str, saved: str) -> bool:
    if said == saved:
        return True
    return (min(len(said), len(saved)) >= _MIN_FUZZY and said[0] == saved[0]
            and _one_letter_apart(said, saved))


def is_exact_name(label: str, who: str) -> bool:
    return bool(label) and _words(label) == _words(spoken_name(who))


def fits_name(label: str, who: str) -> bool:
    """[label] is the person [who], by full name or by some of its words."""
    if is_exact_name(label, who):
        return True
    said, saved = _words(spoken_name(who)), _words(label)
    if not said or _SEVERAL.search(label) or _QUOTE.search(label):
        return False
    if max(map(len, said)) < MIN_WORD:
        return False
    return all(any(_same_word(s, w) for w in saved) for s in said)


def best_names(labels: list[str], who: str) -> list[str]:
    """The labels that fit best: the full name, else the same words, else a similar spelling."""
    exact = [label for label in labels if is_exact_name(label, who)]
    if exact:
        return exact
    fitting = [label for label in labels if fits_name(label, who)]
    said = set(_words(spoken_name(who)))
    return [label for label in fitting if said <= set(_words(label))] or fitting


def similar_spellings(who: str) -> list[str]:
    """One-word names speech recognition may have meant: "Nihal" or "Nikhil" for "Nihil"."""
    name = spoken_name(who)
    if len(name) < _MIN_FUZZY or not name.isalpha() or not name.isascii():
        return []
    vowels = [name[:i] + v + name[i + 1:] for i in range(1, len(name)) if name[i] in "aeiou"
              for v in "aeiou"]
    dropped = [name[:i] + name[i + 1:] for i in range(1, len(name)) if len(name) > _MIN_FUZZY]
    return [n for n in dict.fromkeys(vowels + dropped) if n != name]
