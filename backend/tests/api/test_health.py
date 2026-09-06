import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.api


def test_liveness_reports_only_process_status(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_no_business_endpoints_are_advertised(client):
    schema = client.get("/openapi.json").json()
    assert set(schema["paths"]) == {"/health/live"}


def test_production_does_not_expose_api_documentation():
    settings = Settings(_env_file=None, app_env="production", cors_origins=[])
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/health/live").status_code == 200
