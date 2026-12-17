"""Maga port E04/B23: the family adds a medicine reminder; the server only relays it to the phone.

The phone saves it as a FAMILY reminder, which rings only while medicine_from_family is ON there.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from tests.companion.test_family_link import _claim_by_code, _create, _register

MET = {"label": "Metformin", "times": ["08:00", "21:00"], "purpose": "sugar"}


def _paired(client: TestClient) -> tuple[dict[str, str], str, dict[str, str]]:
    device = _register(client)
    claimed = _claim_by_code(client, _create(client, device)["pairing_code"])
    return device, claimed["family_id"], {"X-Caregiver-Token": claimed["caregiver_token"]}


def test_reminder_is_delivered_once_then_dropped_from_server() -> None:
    with TestClient(app) as client:
        device, fam, cg = _paired(client)
        resp = client.post(f"/v1/family/{fam}/medicine", headers=cg, json=MET)
        assert resp.status_code == 200, resp.text
        assert resp.json() == {"queued": True}
        first = client.get("/v1/family/poke/poll", headers=device).json()
        [med] = first["medicines"]
        assert med["label"] == "Metformin"
        assert med["times"] == ["08:00", "21:00"]
        assert med["purpose"] == "sugar"
        assert med["id"].startswith("fam_")
        assert "medicines" not in client.get("/v1/family/poke/poll", headers=device).json()


def test_edit_keeps_the_id_the_family_gives() -> None:
    with TestClient(app) as client:
        device, fam, cg = _paired(client)
        body = {**MET, "id": "fam_abc123", "times": ["09:00"]}
        assert client.post(f"/v1/family/{fam}/medicine", headers=cg, json=body).status_code == 200
        [med] = client.get("/v1/family/poke/poll", headers=device).json()["medicines"]
        assert med["id"] == "fam_abc123"


def test_needs_the_caregiver_token_of_this_household() -> None:
    with TestClient(app) as client:
        _, fam, _ = _paired(client)
        _, _, other_cg = _paired(client)
        assert client.post(f"/v1/family/{fam}/medicine", json=MET).status_code in (400, 403)
        assert (
            client.post(f"/v1/family/{fam}/medicine", headers=other_cg, json=MET).status_code == 403
        )


def test_rejects_bad_labels_and_times() -> None:
    with TestClient(app) as client:
        _, fam, cg = _paired(client)
        for bad in (
            {**MET, "label": "OTP 482913"},
            {**MET, "label": ""},
            {**MET, "times": []},
            {**MET, "times": ["25:00"]},
            {**MET, "times": ["08:00"] * 7},
            {**MET, "purpose": "poison"},
            {**MET, "id": "../x"},
            {**MET, "days": [0]},
        ):
            resp = client.post(f"/v1/family/{fam}/medicine", headers=cg, json=bad)
            assert resp.status_code in (400, 422), bad


def test_queue_is_capped_until_the_phone_collects() -> None:
    with TestClient(app) as client:
        device, fam, cg = _paired(client)
        for _ in range(10):
            assert (
                client.post(f"/v1/family/{fam}/medicine", headers=cg, json=MET).status_code == 200
            )
        assert client.post(f"/v1/family/{fam}/medicine", headers=cg, json=MET).status_code == 429
        assert len(client.get("/v1/family/poke/poll", headers=device).json()["medicines"]) == 10
        assert client.post(f"/v1/family/{fam}/medicine", headers=cg, json=MET).status_code == 200


PHONE_LIST = {
    "medicines": [
        {"id": "fam_abc123", "label": "Metformin", "times": ["21:00", "08:00"],
         "purpose": "sugar", "source": "family", "active": True},
        {"id": "local_1", "label": "Amlodipine", "times": ["07:00"], "source": "local"},
    ]
}


def test_family_sees_the_list_the_phone_reports() -> None:
    with TestClient(app) as client:
        device, fam, cg = _paired(client)
        empty = client.get(f"/v1/family/{fam}/medicines", headers=cg).json()
        assert empty == {"medicines": [], "waiting": [], "updated_at": None}
        sent = client.post("/v1/family/phone/medicines", headers=device, json=PHONE_LIST)
        assert sent.status_code == 200, sent.text
        body = client.get(f"/v1/family/{fam}/medicines", headers=cg).json()
        assert [m["label"] for m in body["medicines"]] == ["Amlodipine", "Metformin"]
        met = body["medicines"][1]
        assert met["times"] == ["08:00", "21:00"]
        assert met["purpose"] == "sugar" and met["source"] == "family" and met["active"]
        assert body["updated_at"]


def test_a_new_report_replaces_the_old_list() -> None:
    with TestClient(app) as client:
        device, fam, cg = _paired(client)
        client.post("/v1/family/phone/medicines", headers=device, json=PHONE_LIST)
        client.post("/v1/family/phone/medicines", headers=device, json={"medicines": []})
        assert client.get(f"/v1/family/{fam}/medicines", headers=cg).json()["medicines"] == []


def test_sent_medicine_shows_as_waiting_until_the_phone_lists_it() -> None:
    with TestClient(app) as client:
        device, fam, cg = _paired(client)
        client.post(f"/v1/family/{fam}/medicine", headers=cg, json={**MET, "id": "fam_abc123"})
        [waiting] = client.get(f"/v1/family/{fam}/medicines", headers=cg).json()["waiting"]
        assert waiting["label"] == "Metformin"
        client.post("/v1/family/phone/medicines", headers=device, json=PHONE_LIST)
        body = client.get(f"/v1/family/{fam}/medicines", headers=cg).json()
        assert body["waiting"] == []


def test_list_needs_this_households_token_and_a_paired_phone() -> None:
    with TestClient(app) as client:
        _, fam, _ = _paired(client)
        _, _, other_cg = _paired(client)
        assert client.get(f"/v1/family/{fam}/medicines", headers=other_cg).status_code == 403
        lone = _register(client)
        assert client.post(
            "/v1/family/phone/medicines", headers=lone, json=PHONE_LIST
        ).status_code == 404


def test_phone_list_refuses_otp_like_labels() -> None:
    with TestClient(app) as client:
        device, _, _ = _paired(client)
        bad = {"medicines": [{"id": "x", "label": "OTP 482913", "times": ["08:00"]}]}
        assert client.post(
            "/v1/family/phone/medicines", headers=device, json=bad
        ).status_code in (400, 422)


def test_revoke_drops_the_medicine_list() -> None:
    with TestClient(app) as client:
        device, fam, cg = _paired(client)
        client.post("/v1/family/phone/medicines", headers=device, json=PHONE_LIST)
        assert client.post("/v1/family/pair/revoke", headers=device).status_code == 200
        claimed_again = client.get(f"/v1/family/{fam}/medicines", headers=cg)
        assert claimed_again.status_code in (403, 404)
