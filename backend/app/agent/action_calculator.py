"""Calculator rung for action mode: "work out 25 times 4" pressed key by key, with no model call.

The model pressed wrong keys on a real phone, because the sum on the display is hidden from it like
every other number. Here the keys come from the user's own words and are only looked up on screen.
"""
from __future__ import annotations

import re

from app.agent.action_schemas import MAX_CHUNK_STEPS, WireStep
from app.agent.schemas import Element, ScreenSnapshot

CALCULATOR = "com.google.android.calculator"  # the phone opens its own when this one is missing
MAX_KEYS = 20

_WORDS: tuple[tuple[str, str], ...] = (
    (r"multiplied by|times|into|x|×|\*", "×"), (r"divided by|÷|/", "÷"),
    (r"plus|\+", "+"), (r"minus|−|-", "−"),
)
_KEY_LABELS: dict[str, frozenset[str]] = {
    "×": frozenset({"×", "x", "*", "multiplication", "multiply", "times"}),
    "÷": frozenset({"÷", "/", "division", "divide", "divided by"}),
    "+": frozenset({"+", "plus", "add"}),
    "−": frozenset({"−", "-", "–", "minus", "subtract"}),
    ".": frozenset({".", "point", "decimal point", "dot"}),
    "=": frozenset({"=", "equals", "equal", "calculation"}),
    "C": frozenset({"c", "ac", "clear", "all clear"}),
}
_NUMBER = r"\d+(?:\.\d+)?"
_SUM = re.compile(rf"{_NUMBER}(?: [×÷+−] {_NUMBER})+")
_ASKS = re.compile(r"\bcalculat|\bwork out\b|\bwhat is\b|\bhow much is\b")
_FILLER = frozenset("please can you could open the calculator calculate and then work out what "
                    "is how much do a sum in on using my for me it equals".split())


def match_sum(goal: str) -> list[str] | None:
    """The keys to press, with C first and = last, or None when the goal is not just a sum."""
    text = " ".join(goal.lower().replace(",", "").split()).strip(" .?!=")
    if not _ASKS.search(text):
        return None
    for words, sign in _WORDS:
        text = re.sub(rf"(?<=\d)\s*(?:{words})\s*(?=\d)", f" {sign} ", text)
    found = _SUM.search(text)
    if found is None:
        return None
    rest = f"{text[:found.start()]} {text[found.end():]}".split()
    keys = ["C", *found.group(0).replace(" ", ""), "="]
    if any(word not in _FILLER for word in rest) or len(keys) > MAX_KEYS:
        return None
    return keys


def _key(key: str, snap: ScreenSnapshot) -> Element | None:
    labels = _KEY_LABELS.get(key, frozenset({key}))
    return next((e for e in snap.elements if e.visible and e.clickable
                 and e.role.value != "edit_text"
                 and {(t or "").strip().lower() for t in (e.text, e.desc)} & labels), None)


def next_keys(keys: list[str], pressed: int, snap: ScreenSnapshot) -> list[WireStep] | None:
    """The next few keys, or None when this screen does not show them all."""
    steps: list[WireStep] = []
    for key in keys[pressed: pressed + MAX_CHUNK_STEPS]:
        el = _key(key, snap)
        if el is None:
            return None
        steps.append(WireStep(action="tap", element_id=el.id, label=(el.text or el.desc or key)))
    return steps
