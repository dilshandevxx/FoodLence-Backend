"""End-to-end label analysis, Family Safety Matrix, precautionary safety, KB search, and history isolation tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings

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
    return {"Authorization": f"Bearer {res.json()['tokens']['access_token']}"}


def test_knowledge_base_search_parse_and_detail(client: TestClient) -> None:
    search = client.get("/api/v1/ingredients/search", params={"q": "casein"})
    assert search.status_code == 200
    assert search.json()["total"] >= 1
    first = search.json()["items"][0]

    detail = client.get(f"/api/v1/ingredients/{first['slug']}")
    assert detail.status_code == 200
    assert detail.json()["slug"] == first["slug"]
    assert any(a["code"] == "MILK" for a in detail.json()["allergens"])

    # E-number search (E322 or E211)
    enum_search = client.get("/api/v1/ingredients/search", params={"q": "E211"})
    assert enum_search.status_code == 200
    assert enum_search.json()["total"] >= 1

    # Label parse without saving scan
    parsed = client.post(
        "/api/v1/ingredients/parse",
        json={"raw_text": "Ingredients: Wheat flour, Sugar, Milk powder, Sodium benzoate (E211)"},
    )
    assert parsed.status_code == 200
    assert parsed.json()["matched_count"] >= 3


@pytest.mark.parametrize("ml_enabled", [False, True])
def test_analyze_precautionary_family_matrix_and_history_isolation(
    client: TestClient,
    cleanup_users: list[str],
    monkeypatch: pytest.MonkeyPatch,
    ml_enabled: bool,
) -> None:
    monkeypatch.setattr(settings, "ML_ENABLED", ml_enabled)
    headers_a = _register_and_headers(client, cleanup_users, "scana")
    headers_b = _register_and_headers(client, cleanup_users, "scanb")

    # Configure Profile 1 (Milk allergy) and Profile 2 (Peanut allergy)
    p1 = client.get("/api/v1/profiles", headers=headers_a).json()["items"][0]["profile_id"]
    client.patch(
        f"/api/v1/profiles/{p1}",
        headers=headers_a,
        json={
            "profile_name": "Milk Allergic",
            "allergens": [{"allergen_code": "MILK", "severity": "severe"}],
        },
    )
    p2 = client.post(
        "/api/v1/profiles",
        headers=headers_a,
        json={
            "profile_name": "Peanut Allergic",
            "allergens": [{"allergen_code": "PEANUT", "severity": "severe"}],
        },
    ).json()["profile_id"]

    # Analyze a label containing declared Casein (Milk -> UNSAFE for P1) and precautionary Peanut (CAUTION for P2)
    analyze = client.post(
        "/api/v1/analyze",
        headers=headers_a,
        json={
            "product_name": "Dark Chocolate Wafer",
            "profile_id": p1,
            "ocr_engine": "manual_entry",
            "raw_ocr_text": "Ingredients: Wheat flour, Sugar, Casein, Cocoa powder. May contain traces of peanuts.",
        },
    )
    assert analyze.status_code == 201, analyze.text
    body = analyze.json()
    assert body["safety_result"] == "unsafe"
    assert body["engine_mode"] == ("ml_hybrid" if ml_enabled else "kb_deterministic")
    if ml_enabled:
        assert body["ml_model_version"] == "0.4.0-taxonomy116-temperature-linearsvc"
    else:
        assert body["ml_model_version"] is None
    assert any(f["allergen_code"] == "MILK" and f["finding"] == "unsafe" for f in body["findings"])

    # Family Safety Matrix should show P1=unsafe and P2=caution (precautionary peanut!)
    matrix = {m["profile_id"]: m for m in body["family_matrix"]}
    assert matrix[p1]["safety_result"] == "unsafe"
    assert matrix[p2]["safety_result"] == "caution"

    scan_id = body["scan_id"]

    # Re-evaluate endpoint for P2 returns caution
    reeval = client.post(
        f"/api/v1/history/{scan_id}/evaluate",
        params={"profile_id": p2},
        headers=headers_a,
    )
    assert reeval.status_code == 200
    assert reeval.json()["safety_result"] == "caution"

    # History & Stats visible to User A
    hist = client.get("/api/v1/history", headers=headers_a)
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    stats = client.get("/api/v1/history/stats", headers=headers_a)
    assert stats.status_code == 200
    assert stats.json()["total_scans"] == 1
    assert stats.json()["unsafe_count"] == 1

    # User B cannot access or delete User A's scan (tenant isolation)
    assert client.get(f"/api/v1/history/{scan_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/history/{scan_id}", headers=headers_b).status_code == 404
    assert client.get("/api/v1/history", headers=headers_b).json()["total"] == 0

    # User A can delete their own scan
    assert client.delete(f"/api/v1/history/{scan_id}", headers=headers_a).status_code == 204
