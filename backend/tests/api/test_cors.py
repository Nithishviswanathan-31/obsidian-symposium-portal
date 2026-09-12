import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.mark.parametrize("path", ["/api/v1/auth/participant", "/api/v1/admin/events/event-id"])
def test_credentialed_profile_patch_preflight_is_allowed_for_production_origin(path):
    origin = "https://obsidian-symposium-portal.netlify.app"
    settings = Settings(
        _env_file=None,
        app_env="production",
        firebase_project_id="obsidian-production",
        cors_origins=[origin],
        jwt_signing_key="production-test-key-" + "x" * 32,
    )
    with TestClient(create_app(settings)) as client:
        response = client.options(
            path,
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "PATCH",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "PATCH" in response.headers["access-control-allow-methods"]


def test_credentialed_team_delete_preflight_is_allowed_for_production_origin():
    origin = "https://obsidian-symposium-portal.netlify.app"
    settings = Settings(
        _env_file=None,
        app_env="production",
        firebase_project_id="obsidian-production",
        cors_origins=[origin],
        jwt_signing_key="production-test-key-" + "x" * 32,
    )
    with TestClient(create_app(settings)) as client:
        response = client.options(
            "/api/v1/me/teams/team-id",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "DELETE",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "DELETE" in response.headers["access-control-allow-methods"]
