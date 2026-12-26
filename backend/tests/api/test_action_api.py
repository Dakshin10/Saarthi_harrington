"""Action mode over the API: POST /v1/sessions/{id}/action and the session stream."""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.agent.nodes import action_agent as aa
from app.main import app

LAUNCHER = {
    "snapshot_id": "snap_l",
    "package": "com.android.launcher",
    "screen_signature": "sig_l",
    "elements": [
        {"id": "e0", "role": "button", "text": "Calendar", "clickable": True, "visible": True,
         "region": "middle_center", "bounds_norm": [0.1, 0.2, 0.3, 0.3]},
    ],
}
EDITOR = {
    "snapshot_id": "snap_e",
    "package": "com.google.android.calendar",
    "screen_signature": "sig_e",
    "elements": [
        {"id": "e0", "role": "edit_text", "text": "Mother's birthday", "clickable": True,
         "visible": True, "region": "top_center", "bounds_norm": [0.1, 0.1, 0.9, 0.2]},
        {"id": "e1", "role": "button", "text": "Save", "clickable": True, "visible": True,
         "region": "top_right", "bounds_norm": [0.8, 0.02, 0.98, 0.08]},
    ],
}


def _session(client: TestClient) -> tuple[str, dict[str, str]]:
    reg = client.post("/v1/devices/register", json={
        "app_version": "0.1.0", "android_sdk": 34, "device_model": "Pixel 7", "locale": "en-IN",
    })
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['device_token']}"}
    sess = client.post("/v1/sessions", json={"entry_point": "home_mic", "ui_locale": "en-IN"},
                       headers=headers)
    assert sess.status_code == 201
    return sess.json()["session_id"], headers


@pytest.fixture
def no_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(prompt: str, **kwargs: Any) -> dict[str, Any]:
        raise AssertionError("no model call expected")

    monkeypatch.setattr(aa, "call_action_model", boom)


def test_http_calendar_run_stops_at_confirm_before_save(no_model: None) -> None:
    with TestClient(app) as client:
        sid, headers = _session(client)
        r = client.post(f"/v1/sessions/{sid}/action", headers=headers, json={
            "type": "action_start", "seq": 1, "goal": "Add Mother's birthday on 14 March at 9 am",
            "language": "en", "local_date": "2026-12-18", "screen": LAUNCHER,
        })
        assert r.status_code == 200, r.text
        (step,) = r.json()["messages"]
        assert step["type"] == "action_step" and step["rung"] == "intent"
        assert step["steps"][0]["intent"]["title"] == "Mother's birthday"

        r = client.post(f"/v1/sessions/{sid}/action", headers=headers, json={
            "type": "action_result", "seq": 2, "run_id": step["run_id"],
            "command_id": step["command_id"], "outcome": "DONE", "executed": 1, "screen": EDITOR,
        })
        (confirm,) = r.json()["messages"]
        assert confirm["type"] == "confirm_action" and confirm["requires_confirm"] is True
        assert confirm["steps"][0]["label"] == "Save"
        assert confirm["details"]["kind"] == "save"
        assert confirm["details"]["body"] == "Mother's birthday"
        assert step["details"] is None

        # Replayed seq is rejected; coordinates in a client message are rejected by the schema.
        dup = client.post(f"/v1/sessions/{sid}/action", headers=headers, json={
            "type": "action_control", "seq": 2, "run_id": step["run_id"], "command": "STOP"})
        assert dup.status_code == 409
        bad = client.post(f"/v1/sessions/{sid}/action", headers=headers, json={
            "type": "action_result", "seq": 3, "run_id": step["run_id"],
            "command_id": confirm["command_id"], "outcome": "DONE", "x": 5, "y": 9})
        assert bad.status_code == 422

        r = client.post(f"/v1/sessions/{sid}/action", headers=headers, json={
            "type": "action_result", "seq": 4, "run_id": step["run_id"],
            "command_id": confirm["command_id"], "outcome": "REFUSED", "executed": 0,
            "confirm": "denied", "screen": EDITOR,
        })
        (done,) = r.json()["messages"]
        assert done["type"] == "action_done" and done["outcome"] == "stopped"


def test_action_endpoint_requires_auth_and_own_session() -> None:
    with TestClient(app) as client:
        sid, _ = _session(client)
        _, other = _session(client)
        msg = {"type": "action_control", "seq": 1, "run_id": "r", "command": "STOP"}
        assert client.post(f"/v1/sessions/{sid}/action", json=msg).status_code in (401, 403)
        assert client.post(f"/v1/sessions/{sid}/action", headers=other, json=msg).status_code == 404


def test_stream_action_messages_and_guide_traffic_unchanged(no_model: None) -> None:
    with TestClient(app) as client:
        sid, headers = _session(client)
        with client.websocket_connect(f"/v1/sessions/{sid}/stream", headers=headers) as ws:
            assert ws.receive_json()["type"] == "ack"
            ws.send_json({"type": "action_start", "seq": 1, "goal": "set a timer for 10 minutes",
                          "language": "hi", "screen": LAUNCHER})
            assert ws.receive_json()["ack_seq"] == 1
            step = ws.receive_json()
            assert step["type"] == "action_step"
            assert step["steps"][0]["intent"] == {"kind": "SET_TIMER", "seconds": 600}
            ws.send_json({"type": "action_control", "seq": 2, "run_id": step["run_id"],
                          "command": "STOP"})
            assert ws.receive_json()["ack_seq"] == 2
            done = ws.receive_json()
            assert done["type"] == "action_done" and done["speech_text"] == "रोक दिया।"
            # A malformed action message gets a non-retryable error, not a crash.
            ws.send_json({"type": "action_result", "seq": 3, "run_id": "r"})
            err = ws.receive_json()
            assert err["type"] == "error" and err["code"] == "INVALID_EVENT"


def test_a_repeated_message_gets_the_same_answer_and_is_not_planned_twice(no_model: None) -> None:
    with TestClient(app) as client:
        sid, headers = _session(client)
        start = {"type": "action_start", "seq": 1, "language": "en", "local_date": "2026-12-18",
                 "goal": "Add Mother's birthday on 14 March at 9 am", "screen": LAUNCHER}
        url = f"/v1/sessions/{sid}/action"
        first = client.post(url, headers=headers, json=start)
        again = client.post(url, headers=headers, json=start)
        assert first.status_code == again.status_code == 200
        assert first.json() == again.json() and first.json()["messages"]
        other = client.post(url, headers=headers, json={**start, "goal": "Open the camera"})
        assert other.status_code >= 400, "an old number with other words is still refused"
