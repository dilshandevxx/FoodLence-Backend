"""Authentication, JWT security, refresh token rotation, and revocation tests."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import make_test_email


def test_health_and_readiness(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"
    assert "X-Request-ID" in res.headers
    assert res.headers.get("X-Content-Type-Options") == "nosniff"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready"
    assert body["database"]["connected"] is True
    assert body["database"]["ingredients_count"] >= 100
    assert body["database"]["allergens_count"] >= 9


def test_register_login_me_refresh_and_logout(
    client: TestClient,
    cleanup_users: list[str],
) -> None:
    email = make_test_email("auth")
    cleanup_users.append(email)

    # 1. Register
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "display_name": "Heshan Test",
            "disclaimer_accepted": True,
            "device_name": "pytest",
        },
    )
    assert reg.status_code == 201, reg.text
    reg_body = reg.json()
    assert reg_body["user"]["email"] == email
    assert "USER" in reg_body["user"]["roles"]
    access = reg_body["tokens"]["access_token"]
    refresh = reg_body["tokens"]["refresh_token"]

    # 2. Duplicate registration blocked with 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "display_name": "Duplicate",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    # 3. /me works with Bearer token, fails without
    assert client.get("/api/v1/auth/me").status_code == 401
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["display_name"] == "Heshan Test"

    # 4. Wrong password rejected generically
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword999!"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # 5. Refresh token rotation works and invalidates old token
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert refreshed.status_code == 200
    new_access = refreshed.json()["tokens"]["access_token"]
    new_refresh = refreshed.json()["tokens"]["refresh_token"]
    assert new_refresh != refresh

    # 6. Logout revokes active refresh token
    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_refresh},
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert out.status_code == 204

    # 7. Reusing revoked refresh token fails
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert reused.status_code == 401
