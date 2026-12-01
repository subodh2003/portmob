"""Authentication, OTP gating, password login, and role onboarding tests."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.conftest import auth_headers, login_via_otp


def test_dev_mock_otp_login_and_me(client: TestClient) -> None:
    req = client.post("/api/v1/auth/request-otp", json={"phone": "9876543210"})
    assert req.status_code == 200
    assert req.json()["phone"] == "+919876543210"

    bad_otp = client.post(
        "/api/v1/auth/verify-otp",
        json={"phone": "9876543210", "otp": "000000"},
    )
    assert bad_otp.status_code == 401

    token, _ = login_via_otp(client, "9876543210", "Ramesh Driver", roles=["DRIVER"])
    me = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    body = me.json()
    assert body["phone"] == "+919876543210"
    assert body["roles"] == ["DRIVER"]


def test_mock_otp_disabled_in_production(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ENABLE_DEV_MOCK_OTP", "true")
    get_settings.cache_clear()

    req = client.post("/api/v1/auth/request-otp", json={"phone": "9876543210"})
    assert req.status_code == 400

    ver = client.post(
        "/api/v1/auth/verify-otp",
        json={"phone": "9876543210", "otp": "123456"},
    )
    assert ver.status_code == 400


def test_password_register_login_and_cannot_self_assign_admin(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register-password",
        json={
            "phone": "9811111111",
            "password": "StrongPassword@1",
            "full_name": "Suresh Transporter",
            "email": "suresh@example.com",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    admin_attempt = client.post(
        "/api/v1/auth/onboarding/roles",
        headers=auth_headers(token),
        json={"roles": ["ADMIN"]},
    )
    assert admin_attempt.status_code == 403

    bad_login = client.post(
        "/api/v1/auth/login-password",
        json={"phone": "9811111111", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/api/v1/auth/login-password",
        json={"phone": "9811111111", "password": "StrongPassword@1"},
    )
    assert good_login.status_code == 200


def test_protected_routes_require_auth(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/driver/loads").status_code == 401
    assert client.get("/api/v1/provider/loads").status_code == 401
    assert client.get("/api/v1/admin/users").status_code == 401
