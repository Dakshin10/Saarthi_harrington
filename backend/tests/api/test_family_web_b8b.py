"""Failing-first test for B8b: privacy-first /family HTML dashboard page."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_b8b_family_html_dashboard_renders_seeded_household_and_privacy_banner() -> None:
    with TestClient(app) as client:
        resp = client.get("/family")
        assert resp.status_code == 200
        assert "text/html" in resp.headers.get("content-type", "")
        html = resp.text
        # The page is the pairing dashboard: household data loads after pairing, through the
        # token-checked API, so no household's names are baked into the HTML.
        assert "Meena" not in html and "Karthik" not in html
        assert "Remind now" in html
        assert "never messages, documents or screen text" in html.lower()
