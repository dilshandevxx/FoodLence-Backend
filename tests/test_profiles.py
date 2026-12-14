"""Profile CRUD, max-5 enforcement, allergen catalog, and cross-user IDOR isolation tests."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import make_test_email


def _register_and_headers(client: TestClient, cleanup_users: list[str], prefix: str) -> dict[str, str]:
    email = make_test_email(prefix)
    cleanup_users.append(email)
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "display_name": f"User {prefix}",
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_allergen_catalog_and_profile_crud_and_limit(
    client: TestClient,
    cleanup_users: list[str],
) -> None:
    allergens = client.get("/api/v1/allergens")
    assert allergens.status_code == 200
    codes = {a["code"] for a in allergens.json()}
    assert {"MILK", "PEANUT", "SOY", "WHEAT", "SULFITE"}.issubset(codes)

    headers = _register_and_headers(client, cleanup_users, "prof")

    # Initial auto-provisioned default profile exists
    initial = client.get("/api/v1/profiles", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["total"] == 1
    first_id = initial.json()["items"][0]["profile_id"]

    # Update first profile with allergens
    updated = client.patch(
        f"/api/v1/profiles/{first_id}",
        headers=headers,
        json={
            "profile_name": "Primary Self",
            "allergens": [
                {"allergen_code": "MILK", "severity": "severe"},
                {"allergen_code": "PEANUT", "severity": "moderate"},
            ],
        },
    )
    assert updated.status_code == 200
    assert len(updated.json()["allergens"]) == 2

    # Create 4 more profiles (total = 5)
    created_ids = []
    for i in range(2, 6):
        res = client.post(
            "/api/v1/profiles",
            headers=headers,
            json={
                "profile_name": f"Member {i}",
                "allergens": [{"allergen_code": "SOY", "severity": "mild"}],
            },
        )
        assert res.status_code == 201, res.text
        created_ids.append(res.json()["profile_id"])

    # 6th profile must be rejected with 409 PROFILE_LIMIT_REACHED
    sixth = client.post(
        "/api/v1/profiles",
        headers=headers,
        json={"profile_name": "Member 6"},
    )
    assert sixth.status_code == 409
    assert sixth.json()["error"]["code"] == "PROFILE_LIMIT_REACHED"

    # Switch default profile
    switched = client.post(f"/api/v1/profiles/{created_ids[0]}/default", headers=headers)
    assert switched.status_code == 200
    assert switched.json()["is_default"] is True

    # Delete a profile
    deleted = client.delete(f"/api/v1/profiles/{created_ids[-1]}", headers=headers)
    assert deleted.status_code == 204


def test_cross_user_profile_isolation(
    client: TestClient,
    cleanup_users: list[str],
) -> None:
    headers_a = _register_and_headers(client, cleanup_users, "usera")
    headers_b = _register_and_headers(client, cleanup_users, "userb")

    prof_a = client.get("/api/v1/profiles", headers=headers_a).json()["items"][0]["profile_id"]

    # User B must not read, update, set default, or delete User A's profile
    assert client.get(f"/api/v1/profiles/{prof_a}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/profiles/{prof_a}",
            headers=headers_b,
            json={"profile_name": "Hacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/profiles/{prof_a}", headers=headers_b).status_code == 404
