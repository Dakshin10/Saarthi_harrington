"""Postal addresses on a screen: hidden before a prompt is built, and never chosen without a yes.

The phone does the same first (AddressText.kt); both read tests/fixtures/address_cases.json. An
address is known by how it is written (a house number, a street, a PIN code), never by the app.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

HIDDEN = "[address]"

# "Tamil Nadu 600027", "560 001": the PIN code that ends an Indian address.
_PIN_CODE = re.compile(r"(?<![\d₹.,])[1-9]\d{2}\s?\d{3}(?![\d.])")
_COUNTRY = re.compile(r"\bIndia\b", re.IGNORECASE)
_STREET = re.compile(
    r"\w[\w.]*\s+(?:street|road|rd|nagar|colony|lane|layou?t?|apartments?|apts|marg|enclave|avenue|"
    r"residency|salai|theru|gali|housing unit|industrial est\w*)\b", re.IGNORECASE)
_PART_OF_ONE = re.compile(
    r"\w[\w.]*\s+(?:post|cross|phase|block|sector|towers?|village|taluk|district|main)\b",
    re.IGNORECASE)
_HOUSE_NUMBER = re.compile(r"#?\s*\d{1,4}[A-Za-z]?(?:\s?[/-]\s?\w{1,5})*", re.IGNORECASE)
_HOUSE_NAMED = re.compile(r"(?:no|door|flat|plot|house|h|d)\b\.?\s*(?:no\b\.?)?\s*#?\w{0,2}\d\w*\b.*",
                          re.IGNORECASE)
_HOUSE_AND_STREET = re.compile(r"\d{1,4}[A-Za-z]?(?:[/-]\w{1,5})?\s+\D+", re.IGNORECASE)
# What follows is an address, however it is written.
_LEAD = re.compile(r"\baddress description is\b\s*:?\s*\S|\baddress name is\b.*,", re.IGNORECASE)
_HERE = re.compile(r"^(.*\b[Cc]urrent [Ll]ocation)\s+[^\w\s]*(?=[A-Z\d])(.+)$")
_DELIVERING = re.compile(r"^\W*(?:delivering|deliver|delivery) to\s+", re.IGNORECASE)
_SEPARATOR = re.compile(r"\s*,\s*|\s+-\s+|\n")
_MIN_WORD = 3
_ICON_FONT = "".join(map(chr, range(0xE000, 0xF900)))  # a symbol before the name of a place
_LONGEST_NAME = 2  # "Home", "Central Station": the user calls the place by that name
_COMMON = frozenset(
    ["the", "and", "for", "from", "with", "open", "show", "find", "book", "ride", "take", "please", "get", "app", "india", "road", "street", "mail", "email", "read", "send", "you", "are", "this", "that", "new", "near", "order", "food", "deliver"])


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) >= _MIN_WORD and w not in _COMMON}


def _is_house(part: str) -> bool:
    return bool(_HOUSE_NUMBER.fullmatch(part) or _HOUSE_NAMED.fullmatch(part))


def looks_like_address(text: str) -> bool:
    if HIDDEN in text or _LEAD.search(text):
        return True
    text = _DELIVERING.sub("", text)
    parts = [p.strip() for p in _SEPARATOR.split(text) if p.strip()]
    if text.count(",") >= 2 and (_PIN_CODE.search(text) or _COUNTRY.search(text)):
        return True
    if len(parts) < 2:
        return False
    streets = [i for i, p in enumerate(parts) if _STREET.search(p)]
    weaker = [i for i, p in enumerate(parts) if _PART_OF_ONE.search(p)]
    if not streets and len(weaker) < 2:
        return False
    if len(streets) + len(weaker) >= 2:
        return True
    houses = [i for i, p in enumerate(parts) if _is_house(p)
              or (_HOUSE_AND_STREET.fullmatch(p) and _STREET.search(p))]
    return bool(houses) and houses[0] <= streets[0]


def mask_address(text: str, goal: str = "") -> str:
    """[text] without an address in it. The name the user gave the place ("Home") stays."""
    here = _HERE.match(text)
    if here:
        return f"{here.group(1)} {HIDDEN}"
    if text.strip() == HIDDEN or not looks_like_address(text):
        return text
    first = next((p.strip() for p in _SEPARATOR.split(text) if p.strip()), "")
    if any(c.isdigit() for c in first) or _LEAD.search(text) or _DELIVERING.match(text):
        return HIDDEN
    if _words(first) & _words(goal):
        return text  # the place that the task is about ("Central Station, ...")
    if len(first.split()) > _LONGEST_NAME or _STREET.search(first) or _PART_OF_ONE.search(first):
        return HIDDEN
    return first if first == HIDDEN else f"{first}, {HIDDEN}"


def places_named(texts: Sequence[str]) -> set[str]:
    """Places that a page names as "Current location X": X is hidden where it stands alone, too."""
    return {m.group(2).strip() for t in texts if (m := _HERE.match(t))}


def is_one_of(text: str, places: set[str]) -> bool:
    return bool(places) and text.lstrip(_ICON_FONT + " ").rstrip() in places


# --- Choosing one -------------------------------------------------------------------------------

_CHOOSER = re.compile(
    r"\b(?:select|choose|pick|saved|add|set|change|search|confirm)\b(?:\s+(?:a|an|the|your|my|new|"
    r"saved|delivery|another|different)){0,3}\s+(?:address(?:es)?|location)\b"
    r"|\buse (?:my |your |this )?current location\b", re.IGNORECASE)
_TRIP = re.compile(r"\b(?:drop|destination|pick[- ]?up|where (?:to|do you want))\b", re.IGNORECASE)
_CHOOSES = re.compile(
    r"^\W*(?:deliver (?:here|to this)\b.*|(?:confirm|save|use)(?: this| my| the)?(?: delivery)? "
    r"(?:address|location)(?: details)?|set as (?:default|delivery)\b.*"
    r"|(?:use|enable|allow|detect|turn on)(?: my| your)? (?:current|device) location\b.*"
    r"|(?:search|enter|add)\b.{0,16}\b(?:location|address)\b.*)$", re.IGNORECASE)
_LARGEST_ROW = 0.25  # share of the screen height: anything taller is a page, not a row


def is_address_page(texts: Sequence[str]) -> bool:
    """Does this page ask which address to use? A header that only shows one does not ask."""
    return (any(_CHOOSER.search(t) for t in texts) and not any(_TRIP.search(t) for t in texts))


def _texts(el: Mapping[str, Any]) -> list[str]:
    return [str(el[k]) for k in ("text", "desc") if el.get(k)]


def _inside(inner: Sequence[float], outer: Sequence[float]) -> bool:
    x, y = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    return outer[0] <= x <= outer[2] and outer[1] <= y <= outer[3]


def address_choice(element_id: str | None, label: str | None,
                   elements: Sequence[Mapping[str, Any]]) -> bool:
    """Would a tap here choose, change or confirm where something is delivered?"""
    target = next((e for e in elements if e.get("id") == element_id), None)
    names = [label or "", *(_texts(target) if target else [])]
    page = [t for e in elements if e.get("visible", True) for t in _texts(e)]
    if any(_TRIP.search(t) for t in page):
        return False  # where a ride goes is the task itself
    if any(_CHOOSES.match(n) for n in names if n) and not (
            target is not None and target.get("role") in ("switch", "checkbox")):
        return True
    if target is None or not is_address_page(page):
        return False
    box = target["bounds_norm"]
    row = target.get("clickable_ancestor_id") or target.get("id")
    same = [t for e in elements if e.get("id") == row or e.get("clickable_ancestor_id") == row
            or (box[3] - box[1] < _LARGEST_ROW and _inside(e["bounds_norm"], box)) for t in _texts(e)]
    return any(looks_like_address(t) for t in [*names, *same])
