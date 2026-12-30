"""Second opinion for public settings requests that did not match a route.

Only an exact allowlisted page can become a clarification chip. Selecting the
chip starts a new read-only page request through the normal policy and proof.
"""
from __future__ import annotations

import asyncio
import re

from app.agent.action_schemas import ActionRun
from app.agent.schemas import ScreenSnapshot
from app.llm.sico import SicoLLMClient

PAGES = ("Battery", "Storage", "Bluetooth", "Wi-Fi", "Location", "Do not disturb")
# Closed vocabulary keeps free-form names, identifiers and chat contents out of the model.
_PUBLIC = frozenset("""
a an all allow am and any apps are available awake at be being battery bluetooth bother
bothers bothering by can cannot check charging charge charger connect connected connection
consuming could data device devices did do does doing drains draining drop dropping
earbuds enough fast files find for free from full getting going gps have headphones help
hot how i in internet is it left life like last location look losing low map maps memory
me mobile much my need network no not notifications of off on open out pair paired pairing
percent phone photos pictures place power quickly quiet remaining room running see settings
show signal silence silent sleep so sound space speaker storage stop taking tell that the
this to track turn up use used using very want what whats where which why wifi wi fi
wireless with work would you disturb dnd alerts interruptions keeps keep videos gone
app photo paired earphones connect devices depleting disk eats drain disconnects
night get
""".split())


def eligible(run: ActionRun, snap: ScreenSnapshot) -> str | None:
    if (snap.sensitive or snap.keyboard_visible or run.executed or run.steering or run.spoken
            or run.language != "en" or len(run.goal) > 160):
        return None
    if not (snap.package in {"com.android.settings", "com.miui.home", "com.sec.android.app.launcher",
                             "com.google.android.apps.nexuslauncher", "com.android.launcher",
                             "com.android.launcher3", "com.bbk.launcher"}):
        return None
    words = re.sub(r"[?.!,\-]", " ", run.goal.lower()).split()
    if not 2 <= len(words) <= 24 or not set(words).issubset(_PUBLIC):
        return None
    return " ".join(words)


def supported(request: str, choice: str) -> bool:
    """Require independent topic evidence. A model cannot extend these limits."""
    words = set(request.split())
    # A symptom is not always a request to change a system setting. In particular
    # mobile data, per-app alerts, RAM capacity and charging are distinct tasks.
    if words & {"app", "apps", "mobile", "data", "charge", "charging", "charger", "cannot", "off"}:
        return False
    evidence = {
        "Battery": {"battery", "power", "drain", "drains", "draining", "depleting"},
        "Storage": {"storage", "space", "room", "disk"},
        "Bluetooth": {"bluetooth", "pair", "pairing"},
        "Wi-Fi": {"wifi"},
        "Location": {"location", "gps"},
        "Do not disturb": {"quiet", "dnd", "interruptions"},
    }
    if "connect" in words:
        evidence["Bluetooth"].update({"headphones", "earbuds", "earphones", "speaker"})
    if "wireless" in words or "wi fi" in request:
        evidence["Wi-Fi"].update({"internet", "wi"})
    if "do not disturb" in request:
        evidence["Do not disturb"].add("disturb")
    matches = {name for name, cues in evidence.items() if words & cues}
    remaining = set(request.replace("do not disturb", "").split())
    return matches == {choice} and not remaining.intersection({"not", "dont", "stop"})


async def suggest(request: str) -> tuple[str | None, str]:
    if not any(supported(request, page) for page in PAGES):
        return None, "unsupported"
    try:
        choice, reason = await asyncio.wait_for(SicoLLMClient().suggest_page(request, PAGES), timeout=4.0)
        if choice is not None and not supported(request, choice):
            return None, "unsupported"
        return choice, reason
    except asyncio.TimeoutError:
        return None, "timeout"
    except ValueError:
        return None, "unavailable"
