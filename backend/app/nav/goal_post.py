"""What proves that a guide reached its goal.

A word on the screen never does: "Screen timeout" is the name of a menu row, so a guide that
looked for it ended before anything was changed. Only the phone's own state counts: the setting
itself (read by the phone), or the position of a switch.
"""
from __future__ import annotations

import re

from app.agent.schemas import (
    Postcondition,
    PostconditionDeviceState,
    PostconditionElementState,
    PostconditionInPlace,
)

_FILLER = re.compile(
    r"\b(?:please|can|could|you|i|want|need|would|like|to|how|do|the|a|my|me|help|phone|phones|s)\b"
)
_DEVICES = {
    "wifi": "wifi",
    "bluetooth": "bluetooth",
    "torch": "torch",
    "torchlight": "torch",
    "flashlight": "torch",
}
_NAME = rf"(?P<name>{'|'.join(_DEVICES)})"
_SWITCH = tuple(
    re.compile(p)
    for p in (
        rf"(?:turn|switch) (?P<want>on|off) {_NAME}",
        rf"(?:turn |switch )?{_NAME} (?P<want>on|off)",
        rf"(?P<want>enable|disable) {_NAME}",
    )
)
_WANT = {"on": "on", "enable": "on", "off": "off", "disable": "off"}
_TIMEOUT = re.compile(
    r"(?:change|set|adjust) (?:screen|display) time ?out(?: (?P<n>\d+) (?P<unit>second|minute)s?)?"
)


def device_goal(request: str) -> PostconditionDeviceState | None:
    """The phone state a plain request asks for, or None when any other word is left over.

    Strict on purpose: "turn on Wi-Fi hotspot" is not a request for Wi-Fi.
    """
    text = re.sub(r"\bwi[\s-]fi\b", "wifi", request.lower())
    text = re.sub(r"\bflash light\b", "flashlight", text)
    text = _FILLER.sub(" ", re.sub(r"[^a-z0-9]+", " ", text))
    text = " ".join(text.split())
    for pattern in _SWITCH:
        match = pattern.fullmatch(text)
        if match:
            return PostconditionDeviceState(
                device=_DEVICES[match["name"]], want=_WANT[match["want"]]  # type: ignore[arg-type]
            )
    match = _TIMEOUT.fullmatch(text)
    if match is None:
        return None
    seconds = int(match["n"]) * (60 if match["unit"] == "minute" else 1) if match["n"] else None
    return PostconditionDeviceState(device="screen_timeout", want="changed", seconds=seconds)


def goal_post_for(check: Postcondition | None, *requests: str | None) -> Postcondition | None:
    """The check that may end a guide early, or None when the phone cannot prove the goal.

    Without one the guide finishes only after its last step, and the phone then asks the user.
    """
    for request in requests:
        wanted = device_goal(request or "")
        if wanted is not None:
            return wanted
    if isinstance(check, PostconditionElementState) and check.element_state.checked is not None:
        return check
    if isinstance(check, PostconditionInPlace) and check.node_state is not None:
        return check if check.node_state.checked is not None else None
    return None
