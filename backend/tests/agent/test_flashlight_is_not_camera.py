"""Intent: a flashlight request means the phone's torch setting, never the Camera app.

The outcome the user wants ("light on") decides the route, not a keyword overlap with the
camera's flash. Gemini receives the same rule per screen (app/vision/gemini/prompts.py).
"""

from __future__ import annotations

import pytest

from app.agent.intent_fidelity import resolve_literal_package
from app.agent.nodes.intent import _match_installed_app_label
from app.agent.nodes.plan import _has_system_setting_keyword, _match_implicit_device_app

_APPS = [
    {"label": "Camera", "package_name": "com.sec.android.app.camera"},
    {"label": "Phone", "package_name": "com.samsung.android.dialer"},
]


@pytest.mark.parametrize(
    "text",
    [
        "help me turn on my flashlight",
        "how do i turn on my flashlight",
        "switch off the torch",
        "turn on phone flashlight",
    ],
)
def test_flashlight_is_a_system_setting_not_the_camera(text: str) -> None:
    assert _has_system_setting_keyword(text)
    assert _match_implicit_device_app([text], _APPS) is None
    assert resolve_literal_package(text) not in {
        "com.android.camera2",
        "com.sec.android.app.camera",
    }
    assert _match_installed_app_label(text, _APPS) is None


def test_taking_a_photo_still_opens_the_camera() -> None:
    assert _match_implicit_device_app(["take a photo"], _APPS) == "com.sec.android.app.camera"
