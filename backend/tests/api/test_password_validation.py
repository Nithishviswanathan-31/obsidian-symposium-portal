from app.api.auth import get_auth_service


def test_password_validation_never_echoes_request_secret(client, caplog):
    client.app.dependency_overrides[get_auth_service] = lambda: object()
    secret = "test-only-invalid-" + "x" * 140
    response = client.post("/api/v1/auth/login", json={"email": "test@example.com", "password": secret})
    assert response.status_code == 422
    assert secret not in response.text
    assert secret not in caplog.text
    assert "input" not in response.text
