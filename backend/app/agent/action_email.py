"""An email that one intent fills in: address, subject and text. The user checks it and taps Send.

The understanding step words the request as `Write an email to <address> with the subject
"<subject>" saying "<message>"`. An address is used only when the user said it; a name alone leaves
"To" empty.
"""
from __future__ import annotations

import re
from typing import Any

GMAIL = "com.google.android.gm"
MAX_SUBJECT = 120
MAX_BODY = 1200

_ADDRESS = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", re.IGNORECASE)
_START = (r"(?:(?:please|can you|could you|just|kindly|help me(?: to)?|i want to|i need to) )*"
          r"(?:write|draft|compose|send|type|prepare)(?: me)?(?: an?| the)?(?: \w+){0,2}? (?:e-?mail|mail)\b")
_ABOUT = re.compile(rf"^{_START}", re.IGNORECASE)
_BARE = re.compile(rf"{_START}(?: to (?P<to>\S+@\S+|(?:(?!that\b|about\b|say|and\b)[^\s\"“”]+ ?){{1,3}}))?",
                   re.IGNORECASE)
_FORM = re.compile(
    rf"{_START}(?: to (?P<to>.{{1,120}}?))?"
    r"(?:,? (?:with (?:the )?subject|about) [\"“](?P<subject>[^\"“”]*)[\"”])?"
    r",? (?:and )?say(?:ing)?[:,]? [\"“](?P<text>.+)[\"”]", re.IGNORECASE | re.DOTALL)


def is_email_request(goal: str) -> bool:
    """The request is to write an email: whatever the email says is not a request to Saarthi."""
    return _ABOUT.match(" ".join(goal.split())) is not None


_EMPTY = re.compile(
    r"(?:open|go to) (?:the )?(?:gmail|e-?mail|mail)(?: app)? (?:and |to )?(?:then )?"
    r"(?:start|open|create|compose|write|begin) (?:an? )?(?:new |blank |empty )?(?:e-?mail|mail|draft|message)"
    r"|(?:start|open|create|compose|begin) (?:an? )?(?:new|blank|empty) (?:e-?mail|mail|draft)", re.IGNORECASE)


def asks_for_empty_email(spoken: str) -> bool:
    """"Open Gmail and start a new email": the user will write it, so its text is not asked for."""
    return _EMPTY.fullmatch(" ".join(spoken.split()).strip(" .?!")) is not None


_SECRET = re.compile(r"\b(?:otp|pin|password|cvv)\b", re.IGNORECASE)


def holds_a_secret(goal: str) -> bool:
    """An email that gives a code or a password away is not written."""
    return _SECRET.search(goal) is not None


def match_email(goal: str) -> dict[str, Any] | None:
    """What to fill in, or None when [goal] is not an email in the known form."""
    said = " ".join(goal.split()).strip()
    found = _FORM.fullmatch(said.rstrip(" ."))
    if found is not None:
        address = _ADDRESS.search(found.group("to") or "")
        return {"kind": "WRITE_EMAIL", "to": address.group(0) if address else "",
                "subject": (found.group("subject") or "").strip()[:MAX_SUBJECT],
                "text": found.group("text").strip()[:MAX_BODY]}
    bare = _BARE.fullmatch(said.strip(" .?!"))
    if bare is None:
        return None
    address = _ADDRESS.search(bare.group("to") or "")
    return {"kind": "WRITE_EMAIL", "to": address.group(0) if address else "", "subject": "", "text": ""}


def _letters(text: str) -> str:
    """"ravi dot k at example dot com" and "ravi.k@example.com" are the same address."""
    spoken = re.sub(r"\bat the rate(?: of)?\b|\bat\b", "@", text.casefold())
    spoken = re.sub(r"\b(?:dot|point)\b", ".", spoken)
    spoken = re.sub(r"\bunderscore\b", "_", spoken)
    spoken = re.sub(r"\b(?:dash|hyphen)\b", "-", spoken)
    return re.sub(r"\s+", "", spoken)


def without_guessed_address(spoken: str, command: str) -> str:
    """Takes an address that the user did not say out of the restated request."""
    said = _letters(spoken)
    if is_email_request(command):
        for address in _ADDRESS.findall(command.split("saying", 1)[0]):
            if address.casefold() not in said:
                command = command.replace(f" to {address}", "", 1).replace(address, "", 1)
    return " ".join(command.split())


_LONG_NUMBER = re.compile(r"\d{3,}")


def invents_a_number(spoken: str, command: str) -> bool:
    """A phone number, an amount or a year in the text that the user did not say."""
    email = match_email(command)
    if email is None:
        return False
    said = re.sub(r"\D", "", spoken)
    return any(n not in said for n in _LONG_NUMBER.findall(f"{email['subject']} {email['text']}"))
