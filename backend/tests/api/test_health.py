import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.api


def test_liveness_reports_only_process_status(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_phase3_endpoints_are_advertised(client):
    schema = client.get("/openapi.json").json()
    assert {
        "/health/live", "/health/ready", "/api/v1/auth/register", "/api/v1/auth/login",
        "/api/v1/auth/logout", "/api/v1/auth/me", "/api/v1/auth/password-reset/request",
        "/api/v1/auth/password-reset/confirm", "/api/v1/auth/participant",
        "/api/v1/public/events", "/api/v1/public/events/{event_code}", "/api/v1/public/schedule",
        "/api/v1/admin/events", "/api/v1/admin/events/{event_id}", "/api/v1/admin/events/{event_id}/status",
        "/api/v1/admin/event-categories", "/api/v1/admin/event-categories/{category_id}", "/api/v1/admin/venues", "/api/v1/admin/venues/{venue_id}",
        "/api/v1/admin/schedules", "/api/v1/admin/schedules/{schedule_id}",
        "/api/v1/me/teams", "/api/v1/me/teams/{team_id}", "/api/v1/me/teams/{team_id}/members",
        "/api/v1/me/teams/{team_id}/members/{participant_id}", "/api/v1/me/registrations", "/api/v1/me/registrations/{registration_id}",
        "/api/v1/me/registrations/{registration_id}/payment-order", "/api/v1/me/registrations/{registration_id}/payment/verify",
        "/api/v1/payments/webhook", "/api/v1/admin/payments", "/api/v1/admin/registrations/{registration_id}/payment",
    }.issubset(set(schema["paths"]))


def test_production_does_not_expose_api_documentation():
    settings = Settings(
        _env_file=None,
        app_env="production",
        firebase_project_id="obsidian-production",
        cors_origins=[],
        jwt_signing_key="production-test-key-" + "x" * 32,
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/health/live").status_code == 200


def test_readiness_unconfigured_is_not_liveness(client):
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready", "process_alive": True,
        "firestore_configured": False, "firestore_reachable": False,
    }
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/health/live").status_code == 200


@pytest.mark.parametrize("reachable", [True, False])
def test_configured_readiness_and_no_credential_output(monkeypatch, reachable):
    from unittest.mock import MagicMock

    from app.db import session

    fake_client = MagicMock()
    if not reachable:
        fake_client.collection.return_value.document.return_value.get.side_effect = RuntimeError(
            "PRIVATE_CREDENTIAL_SENTINEL do-not-serialize"
        )
    monkeypatch.setattr(session, "get_firestore_client", lambda settings: fake_client)
    settings = Settings(
        _env_file=None, app_env="test", firebase_project_id="demo-obsidian",
        firestore_emulator_host="127.0.0.1:8080",
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")
    assert response.status_code == (200 if reachable else 503)
    assert response.json()["firestore_configured"] is True
    assert response.json()["firestore_reachable"] is reachable
    assert set(response.json()) == {"status", "process_alive", "firestore_configured", "firestore_reachable"}
    assert "PRIVATE_CREDENTIAL_SENTINEL" not in response.text
    assert "demo-obsidian" not in response.text
    fake_client.collection.return_value.document.return_value.get.assert_called_once_with(retry=None, timeout=2.0)
