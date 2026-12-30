"""The way through YouTube's search, read from the screen with no model call.

Search button, the words, the suggestion with exactly these words, and for "play ..." the video.
In Action mode one intent opens the results (or the video), so only the last part is left.
YouTube does not always tell the phone what its result rows are: the user then picks one herself.
"""
from __future__ import annotations

import re
from typing import Literal, NamedTuple

from app.agent.action_lookups import YOUTUBE, match_search
from app.agent.action_schemas import ActionRun, WireStep
from app.agent.guide_wording import short_title
from app.agent.schemas import Element, ScreenSnapshot

VIDEO_RUNG = "youtube_video"
_WAITS = 2
_PLAYER = "video player"
_TITLE_GAP = 0.1
_AD = re.compile(r"\b(?:sponsored|advertisement|skip ads?|visit site|ad break)\b|^ad(?:\s|$)")
_NOT_A_VIDEO = ("subscribe", "go to channel", "edit suggestion")


class TubeMove(NamedTuple):
    """"video" is the step that opens the video; "choose" leaves the choice to the user."""

    kind: Literal["step", "video", "choose", "playing"]
    step: WireStep | None = None


def _plain(text: str | None) -> str:
    return " ".join((text or "").casefold().split())


def _text(el: Element) -> str:
    return _plain(el.text or el.desc)


def _tap(el: Element, snap: ScreenSnapshot) -> WireStep | None:
    """A tap on the element, or on the row around it."""
    target = el if el.clickable else next(
        (e for e in snap.elements if e.id == el.clickable_ancestor_id and e.clickable), None)
    if target is None or target.disabled or not target.visible or el.disabled:
        return None
    return WireStep(action="tap", element_id=target.id, label=(el.text or el.desc or "").strip())


def _title_words(text: str) -> list[str]:
    # Keep numbers. "Season 5" and "5" are interchangeable, "5" and "6" are not.
    text = re.sub(r"\bseason\s+(?=\d)", "", text.casefold())
    return re.findall(r"\w+", text)


def _matches_title(text: str, query: str) -> bool:
    if _AD.search(text) or text.startswith(_NOT_A_VIDEO):
        return False
    expected = _title_words(query)
    actual = _title_words(text.split(" · ")[0].split(" - play video")[0])
    if not expected or not actual:
        return False
    # A related result or a neighbouring episode is insufficient.
    if re.findall(r"\b\d+\b", " ".join(actual)) != re.findall(r"\b\d+\b", " ".join(expected)):
        return False
    return actual == expected or [w for w in actual if w != "official"] == expected


def video_playing(snap: ScreenSnapshot, query: str) -> bool:
    """Require the active player, its own title, and a playing signal on the same page."""
    if snap.sensitive or snap.package != YOUTUBE or snap.keyboard_visible:
        return False
    shown = [e for e in snap.elements if e.visible]
    if any(_AD.search(_plain(t)) or _plain(t) in ("play video", "paused", "clear")
           for e in shown for t in (e.text, e.desc)):
        return False
    players = [e for e in shown if _PLAYER in (_plain(e.text), _plain(e.desc))]
    if len(players) != 1:
        return False
    player = players[0]
    left, top, right, bottom = player.bounds_norm
    if right - left < 0.6 or bottom - top < 0.15 or top > 0.25:
        return False
    if not any(not e.disabled and _text(e) == "pause video"
               and top <= (e.bounds_norm[1] + e.bounds_norm[3]) / 2 <= bottom
               and left <= (e.bounds_norm[0] + e.bounds_norm[2]) / 2 <= right for e in shown):
        return False
    below = [e for e in shown if e is not player and e.role.value != "edit_text"
             and _text(e) and 0 <= e.bounds_norm[1] - bottom <= _TITLE_GAP]
    if not below:
        return False
    first = min(e.bounds_norm[1] for e in below)
    titles = {_text(e) for e in below if e.bounds_norm[1] == first}
    return len(titles) == 1 and _matches_title(titles.pop(), query)


def _own_search(shown: list[Element], query: str) -> str | None:
    """The words in the search bar of a results page, when the user searched in her own words."""
    clear = next((e for e in shown if _text(e) == "clear"), None)
    if clear is None:
        return None
    middle = (clear.bounds_norm[1] + clear.bounds_norm[3]) / 2
    return next((_text(e) for e in shown if e is not clear and _title_words(_text(e)) == _title_words(query)
                 and e.bounds_norm[1] <= middle <= e.bounds_norm[3]), None)


def _wait_or(run: ActionRun, waits: int, then: TubeMove | None) -> TubeMove | None:
    waited = sum(1 for s in run.executed[-waits:] if s["action"] == "wait")
    return then if waited >= waits else TubeMove("step", WireStep(action="wait"))


def youtube_next(run: ActionRun, snap: ScreenSnapshot) -> TubeMove | None:
    """The next move of a search the goal asks for, or None when this rung cannot tell."""
    asked = match_search(run.goal)
    if asked is None or asked["package"] != YOUTUBE or snap.package != YOUTUBE:
        return None
    if asked.get("play"):
        if video_playing(snap, str(asked["query"])):
            return TubeMove("playing")
        if (any(s.get("rung") == VIDEO_RUNG for s in run.executed)
                or any(e.visible and _text(e) == _PLAYER for e in snap.elements)):
            return _wait_or(run, _WAITS, TubeMove("choose"))
    if run.mode == "action" and not (asked.get("play") and run.intent_used):
        return None
    words = str(asked["query"])
    query = _plain(words)
    shown = [e for e in snap.elements if e.visible]
    field = next((e for e in shown if e.role.value == "edit_text"), None)
    if field is not None:
        if _text(field) != query:
            return TubeMove("step", WireStep(action="type_text", element_id=field.id, text=words,
                                             label="Search"))
        taps = (_tap(e, snap) for e in shown if e is not field and _text(e) == query)
        step = next((s for s in taps if s is not None), None)
        return TubeMove("step", step) if step is not None else None
    own = _own_search(shown, query)
    # Searched: the words were typed, or a suggestion with these words was tapped.
    searched = run.intent_used or any(
        s["action"] == "type_text" or _plain(s.get("label")) == query for s in run.executed)
    if own is not None:
        searched, query = True, own
    if searched and any(_text(e) == query for e in shown):
        if not asked.get("play"):
            return None  # the shared check for a results page ends a plain search
        matches = {tap.element_id: tap for e in shown
                   if _text(e) != query and _matches_title(_text(e), query)
                   and (tap := _tap(e, snap)) is not None}
        step = next(iter(matches.values())) if len(matches) == 1 else None
        if step is not None:
            named = step.model_copy(update={"label": short_title(step.label or "")})
            return TubeMove("video", named)
        return _wait_or(run, 1, TubeMove("choose"))
    if searched:
        return _wait_or(run, _WAITS, TubeMove("choose") if asked.get("play") else None)
    taps = (_tap(e, snap) for e in shown if _text(e) == "search")
    step = next((s for s in taps if s is not None), None)
    return TubeMove("step", step) if step is not None else _wait_or(run, _WAITS, None)
