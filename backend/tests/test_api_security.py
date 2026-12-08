"""Integration tests for FastAPI authentication and signed download security."""

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from app.security import sign_download_token, verify_download_token


def test_health_and_auth_protection(tmp_path):
    test_settings = Settings(
        app_env="test",
        app_secret_key="test-secret-key-must-be-at-least-32-chars",
        owner_access_password="super-secret-password",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        voice_provider="mock",
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200

        unauth_vault = client.get("/api/vault")
        assert unauth_vault.status_code == 401

        bad_login = client.post("/api/auth/login", json={"password": "wrong"})
        assert bad_login.status_code == 401

        good_login = client.post("/api/auth/login", json={"password": "super-secret-password"})
        assert good_login.status_code == 200
        token = good_login.json()["access_token"]

        auth_vault = client.get("/api/vault", headers={"Authorization": f"Bearer {token}"})
        assert auth_vault.status_code == 200
        assert auth_vault.json()["owner_name"] == "Jair Jaimez"
        assert len(auth_vault.json()["anchors"]) == 8


def test_signed_download_token_rejects_tampering():
    settings = Settings(app_secret_key="test-secret-key-must-be-at-least-32-chars")
    token, _ = sign_download_token("session123", settings)
    assert verify_download_token("session123", token, settings) is True
    assert verify_download_token("other_session", token, settings) is False
    assert verify_download_token("session123", token + "tampered", settings) is False
