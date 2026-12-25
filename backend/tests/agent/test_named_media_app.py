"""A video request that names another app is not a YouTube search."""
from __future__ import annotations

import pytest

from app.agent.action_apps import named_app_for
from app.agent.action_lookups import YOUTUBE, match_search
from app.agent.action_understanding import unfaithful


@pytest.mark.parametrize(("said", "package"), [
    ("Open Hotstar movies", "in.startv.hotstar"),
    ("open Spotify song", "com.spotify.music"),
    ("open JioCinema movie", "com.jio.media.ondemand"),
    ("play Netflix movies", "com.netflix.mediaclient"),
    ("show me Sony LIV videos", "com.sonyliv"),
    ("Play Stranger Things on Netflix", "com.netflix.mediaclient"),
])
def test_the_named_app_is_used(said: str, package: str) -> None:
    assert match_search(said) is None
    assert named_app_for(said) == package


@pytest.mark.parametrize("said", [
    "Open Stranger Things video", "play Vettaiyan trailer", "play Spotify video on YouTube",
])
def test_a_title_still_goes_to_youtube(said: str) -> None:
    found = match_search(said)
    assert found is not None and found["package"] == YOUTUBE


def test_the_model_may_not_change_the_app() -> None:
    assert unfaithful("open Hotstar movies", "Search for Hotstar movies on YouTube") == "other_app"
    assert unfaithful("open some movies", "Search for movies on YouTube") is None
    assert unfaithful("open Hotstar movies", "Open Hotstar and show movies") is None
