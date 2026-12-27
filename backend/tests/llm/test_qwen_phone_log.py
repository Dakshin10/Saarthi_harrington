"""The collector of the Qwen phone test, on made-up messages."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

_PATH = Path(__file__).resolve().parents[3] / "scripts" / "qwen_phone_log.py"
_SPEC = importlib.util.spec_from_file_location("qwen_phone_log", _PATH)
assert _SPEC and _SPEC.loader
log = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(log)


def message(run: Path, number: int, way: str, **body: Any) -> None:
    folder = run / "trace" / "sess"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{number:04d}_ws_{way}.json").write_text(
        json.dumps({"at_ms": 1000 * number, "path": "/v1/sessions/s/stream", "body": body}),
        encoding="utf-8")


def screen(name: str) -> dict[str, Any]:
    return {"snapshot_id": name, "screen_signature": name, "package": "org.example.health",
            "elements": [{"id": "e1", "text": "Yoga", "bounds_norm": [0, 0.2, 1, 0.3]}]}


def test_every_step_becomes_one_row_with_who_decided_it(tmp_path: Path) -> None:
    (tmp_path / "current.txt").write_text("R01", encoding="utf-8")
    (tmp_path / "picks.jsonl").write_text(json.dumps({
        "kind": "pick", "at_ms": 5, "run_id": "r", "snapshot_id": "two", "letter": "A", "sure": 0.9,
        "picked_id": "e1", "items": [{"letter": "A", "name": "Yoga"}], "screen_items": 1,
        "reason": "ok", "ms": 300, "asked": [{"tokens_in": 90, "tokens_out": 3, "load_ms": 1}],
    }) + "\n", encoding="utf-8")
    message(tmp_path, 1, "from_phone", type="action_start", mode="guide", screen=screen("one"))
    message(tmp_path, 2, "to_phone", type="action_step", run_id="r", snapshot_id="one",
            rung="intent", steps=[{"action": "open_app", "package": "org.example.health"}])
    message(tmp_path, 3, "from_phone", type="action_result", run_id="r", outcome="DONE",
            executed=1, screen=screen("two"))
    message(tmp_path, 4, "to_phone", type="action_step", run_id="r", snapshot_id="two",
            rung="tree", steps=[{"action": "tap", "element_id": "e1", "label": "Yoga"}])
    message(tmp_path, 5, "from_phone", type="action_result", run_id="r", outcome="INVALID",
            executed=0, reason_code="user_tapped_other", screen=screen("two"))
    message(tmp_path, 6, "to_phone", type="action_done", run_id="r", outcome="failed",
            reason_code="target_not_found")
    collector = log.Collector(tmp_path)
    collector.look()
    collector.look()  # nothing twice
    rows = log.read_rows(tmp_path / "steps.jsonl")
    assert [(r["step"], r["by"], r["did"], r["result"]) for r in rows] == [
        (1, "rule", "open_app", "DONE"), (2, "qwen", "tap", "INVALID"),
        (3, "rule", "end", "failed")]
    assert rows[0]["page_changed"] is True and rows[1]["page_changed"] is False
    assert rows[1]["place"] == [0, 0.2, 1, 0.3] and rows[1]["tokens_in"] == 90
    assert rows[1]["reason"] == "user_tapped_other" and rows[1]["id"] == "R01"

    log.judge(tmp_path, "R01", 2, False, "another item was asked for")
    row = log.task_row(log.last_run(tmp_path, "R01"), "R01", "guide", "no", "wrong item")
    assert (row["rule_steps"], row["qwen_steps"], row["wrong_picks"]) == (1, 1, 1)
    assert row["seconds"] == 5.0


def test_plain_requests_are_read_like_the_stream(tmp_path: Path) -> None:
    folder = tmp_path / "trace" / "sess"
    folder.mkdir(parents=True)
    path = "/v1/sessions/s/action"
    start = {"type": "action_start", "mode": "action", "screen": screen("one")}
    end = {"type": "action_done", "run_id": "r", "outcome": "done", "reason_code": "x"}
    for name, body in (("0001_request", start), ("0002_reply", {"messages": [end]})):
        (folder / f"{name}.json").write_text(
            json.dumps({"at_ms": 1, "path": path, "body": body}), encoding="utf-8")
    log.Collector(tmp_path).look()
    assert [r["did"] for r in log.read_rows(tmp_path / "steps.jsonl")] == ["end"]
