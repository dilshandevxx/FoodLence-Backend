"""Exercise staff access against a temporary, rolled-back account."""
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import engine, get_db
from app.create_admin import create_admin
from app.schemas.auth import RegisterRequest
from app.main import app
from tests.conftest import make_test_email


@pytest.fixture
def staff_db():
    with engine.connect() as conn:
        transaction = conn.begin()

        def session():
            with Session(bind=conn, join_transaction_mode="create_savepoint") as db:
                yield db

        app.dependency_overrides[get_db] = session
        try:
            yield conn
        finally:
            app.dependency_overrides.pop(get_db)
            transaction.rollback()


def test_admin_permissions_and_search(client, staff_db, monkeypatch):
    path = "/api/v1/admin"
    email = make_test_email("staff")
    assert client.get(path + "/overview").status_code == 401
    account = client.post("/api/v1/auth/register", json={
        "email": email, "password": "StrongPassword123!", "display_name": "Staff Test",
    })
    assert account.status_code == 201
    headers = {"Authorization": "Bearer " + account.json()["tokens"]["access_token"]}
    assert client.get(path + "/predictions").status_code == 401
    assert client.get(path + "/predictions", headers=headers).status_code == 403

    def search():
        return client.post(path + "/users/search", headers=headers, json={"query": email})

    assert search().status_code == 403
    assert client.get(path + "/overview", headers=headers).status_code == 403
    credentials = {"email": email, "password": "StrongPassword123!"}
    login = "/api/v1/auth/admin/login"
    assert client.post(login, json=credentials).status_code == 401
    with Session(bind=staff_db, join_transaction_mode="create_savepoint") as db:
        with pytest.raises(ValueError, match="already registered"):
            create_admin(db, RegisterRequest(**credentials, display_name="Duplicate"))
        email = make_test_email("admin")
        credentials["email"] = email
        create_admin(db, RegisterRequest(**credentials, display_name="Dashboard"))
        db.commit()
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 401
    monkeypatch.setattr("app.services.user_service._verify_google_credentials",
                        lambda *args, **kwargs: (email, "Dashboard"))
    assert client.post("/api/v1/auth/google", json={"id_token": "test"}).status_code == 401
    result = client.post(login, json=credentials)
    assert result.status_code == 200
    assert result.json()["user"]["roles"] == ["ADMIN"]
    tokens = result.json()["tokens"]
    headers = {"Authorization": "Bearer " + tokens["access_token"]}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403
    refresh = {"refresh_token": tokens["refresh_token"]}
    assert client.post("/api/v1/auth/refresh", json=refresh).status_code == 401
    result = search()
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert email not in result.text and "password" not in result.text
    assert len(result.json()["items"]) == 1
    assert result.json()["items"][0]["is_admin"]
    assert client.get(path + "/overview?days=31", headers=headers).status_code == 422
    daily = client.get(path + "/overview", headers=headers).json()["daily"]
    assert len({day["day"] for day in daily}) == 7
    assert all(day["low_confidence"] <= day["scans"] for day in daily)
    assert client.post("/api/v1/auth/logout", headers=headers, json=refresh).status_code == 204
    assert search().status_code == 401
    tokens = client.post(login, json=credentials).json()["tokens"]
    headers = {"Authorization": "Bearer " + tokens["access_token"]}
    staff_db.execute(text("""
        DELETE FROM app.user_roles WHERE user_id = (SELECT user_id FROM app.users WHERE email=:email)
        AND role_id = (SELECT role_id FROM app.roles WHERE code='ADMIN')
    """), {"email": email})
    assert search().status_code == 403


def test_status_history_and_analytics(client, staff_db):
    admin = {"email": make_test_email("admin"), "password": "StrongPassword123!"}
    with Session(bind=staff_db, join_transaction_mode="create_savepoint") as db:
        create_admin(db, RegisterRequest(**admin, display_name="Staff"))
        db.commit()
    auth = "/api/v1/auth/"
    base = "/api/v1/admin/"
    staff = client.post(auth + "admin/login", json=admin).json()
    headers = {"Authorization": "Bearer " + staff["tokens"]["access_token"]}
    before = client.get(base + "overview", headers=headers).json()
    creds = {"email": make_test_email("member"), "password": admin["password"]}
    member = client.post(auth + "register", json={**creds, "display_name": "Member"}).json()
    member_headers = {"Authorization": "Bearer " + member["tokens"]["access_token"]}
    uid = member["user"]["user_id"]
    url = base + "users/" + uid
    sid = staff_db.scalar(text("""
        INSERT INTO app.scans(user_id,raw_ocr_text,safety_result,scanned_at)
        VALUES (:id,'private text','safe',clock_timestamp()) RETURNING scan_id
    """), {"id": uid})
    for pos in range(2):
        staff_db.execute(text("""
            WITH mention AS (
                INSERT INTO app.scan_ingredients(scan_id,position_index,detected_text)
                VALUES (:sid,:pos,'salt') RETURNING scan_ingredient_id
            )
            INSERT INTO app.scan_matches(scan_ingredient_id,ingredient_id,match_method,match_score)
            SELECT scan_ingredient_id, ingredient_id, 'exact', 1
            FROM mention CROSS JOIN kb.ingredients WHERE slug='salt'
        """), {"sid": sid, "pos": pos})
    after = client.get(base + "overview", headers=headers).json()
    assert after["registrations"][-1]["total"] == before["registrations"][-1]["total"] + 1
    assert after["daily"][-1]["scans"] == before["daily"][-1]["scans"] + 1
    assert after["previous"] == before["previous"]
    assert "private text" not in str(after)
    assert after["recent"]
    salt = lambda data: sum(r["scans"] for r in data["ingredients"] if r["slug"] == "salt")
    assert salt(after) == salt(before) + 1
    change = dict(active=False, reason="Test suspension", confirmed=True, version=0)

    def status(**args):
        return client.post(url + "/status", headers=headers, json={**change, **args}).status_code

    assert client.get(url, headers=member_headers).status_code == 403
    assert client.post(url + "/status", headers=member_headers, json=change).status_code == 403
    own = base + "users/" + staff["user"]["user_id"]
    assert client.post(own + "/status", headers=headers, json=change).status_code == 403
    assert status(reason="      ") == 422
    assert status(confirmed=False) == 409
    assert status() == 200
    assert client.post(auth + "login", json=creds).status_code == 401
    assert client.get(auth + "me", headers=member_headers).status_code == 401
    details = client.get(url, headers=headers).json()
    assert details["history"][0]["reason"] == change["reason"]
    assert details["scans"] == 1 and not details["is_active"]
    assert status(active=True) == 409
    assert status(active=True, version=details["version"], reason="Issue resolved") == 200
    assert client.get(auth + "me", headers=member_headers).status_code == 401
    assert client.post(auth + "refresh", json={"refresh_token": member["tokens"]["refresh_token"]}).status_code == 401
    assert client.post(auth + "login", json=creds).status_code == 200
    assert len(client.get(url, headers=headers).json()["history"]) == 2


def test_prediction_monitor(client, staff_db, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "CONFIDENCE_THRESHOLD", 0.9)
    credentials = {"email": make_test_email("monitor"), "password": "StrongPassword123!"}
    with Session(bind=staff_db, join_transaction_mode="create_savepoint") as db:
        create_admin(db, RegisterRequest(**credentials, display_name="Monitor"))
        db.commit()
    login = client.post("/api/v1/auth/admin/login", json=credentials).json()
    headers = {"Authorization": "Bearer " + login["tokens"]["access_token"]}
    version = "fixture-" + login["user"]["user_id"]
    url = "/api/v1/admin/predictions"

    def report(**params):
        response = client.get(url, headers=headers, params={"version": version, **params})
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        return response.json()

    assert report()["items"] == []
    sid = staff_db.scalar(text("""
        INSERT INTO app.scans(user_id,raw_ocr_text,safety_result,ml_model_version,is_low_confidence)
        VALUES (:id,'private block','caution',:version,true) RETURNING scan_id
    """), {"id": login["user"]["user_id"], "version": version})
    staff_db.execute(text("""
        INSERT INTO app.scan_ingredients(scan_id,position_index,detected_text,is_precautionary)
        SELECT :sid, n, CASE WHEN n=1 THEN 'test@example.com' ELSE 'phrase ' || n END, n=0
        FROM generate_series(0,22) n
    """), {"sid": sid})
    staff_db.execute(text("""
        INSERT INTO app.scan_matches(scan_ingredient_id,ingredient_id,match_method,match_score)
        SELECT si.scan_ingredient_id, i.ingredient_id, 'model',
               CASE WHEN i.slug='salt' THEN 0.4 ELSE 0.9 END
        FROM app.scan_ingredients si CROSS JOIN kb.ingredients i
        WHERE si.scan_id=:sid AND (si.position_index IN (0,2) AND i.slug='salt'
          OR si.position_index=2 AND i.slug='wheat_flour')
    """), {"sid": sid})
    all_rows = report()
    assert all_rows["scans"] == all_rows["flagged_scans"] == 1
    assert all_rows["mentions"] == 23 and all_rows["model_matches"] == 2
    assert all_rows["low"] == 1 and all_rows["unmatched"] == 21
    assert len(all_rows["items"]) == 20
    assert len(report(page=2)["items"]) == 2
    assert len(report(kind="unmatched", page=2)["items"]) == 1
    low = report(kind="low")["items"]
    assert len(low) == 1 and low[0]["precautionary"] and low[0]["slug"] == "salt"
    assert "private block" not in str(all_rows)
    assert "[withheld]" in str(all_rows["items"] + report(page=2)["items"])
    assert client.get(url, headers=headers, params={"days": 31}).status_code == 422
    assert client.get(url, headers=headers).status_code == 200


def test_admin_knowledge_base(client, staff_db):
    base = "/api/v1/admin/kb"
    assert client.get(base).status_code == 401
    member = client.post("/api/v1/auth/register", json={
        "email": make_test_email(), "password": "StrongPassword123!", "display_name": "Member",
    }).json()
    denied = {"Authorization": "Bearer " + member["tokens"]["access_token"]}
    assert client.get(base + "/history", headers=denied).status_code == 403
    assert client.post(base + "/changes", headers=denied, json={}).status_code == 403
    credentials = {"email": make_test_email("kb"), "password": "StrongPassword123!"}
    with Session(bind=staff_db, join_transaction_mode="create_savepoint") as db:
        create_admin(db, RegisterRequest(**credentials, display_name="KB Test"))
        db.commit()
    staff = client.post("/api/v1/auth/admin/login", json=credentials).json()
    headers = {"Authorization": "Bearer " + staff["tokens"]["access_token"]}

    def catalog():
        return client.get(base, headers=headers).json()

    snapshot = catalog()
    version = snapshot["version"]

    def save(change, status=200, **options):
        nonlocal version
        body = {"version": version, "confirmed": True, "change": change, **options}
        result = client.post(base + "/changes", headers=headers, json=body)
        assert result.status_code == status, result.text
        if status == 200:
            assert result.json()["version"] > version
            version = result.json()["version"]

    group = dict(action="group", name="Test group", description="Test description",
                 code="TEST_GROUP", icon="test", major=False)
    save(group, 400, confirmed=False)
    save(group)
    save(group, 409, version=snapshot["version"])
    gid = next(g["group_id"] for g in catalog()["groups"] if g["code"] == group["code"])
    save(dict(group, group_id=gid, description="Edited description"))
    mapping = dict(group=gid, source="TEAM_REVIEW", certainty="possible", note="Test fixture")
    source = dict(action="create", kind="allergen_source", name="Fixture ingredient",
                  explanation="Only a test", slug="fixture_ingredient", mapping=mapping)
    save(dict(source, mapping=dict(mapping, group=32767)), 400)
    assert catalog()["version"] == version
    save(source)
    save(source, 409)
    uid = next(i["ingredient_id"] for i in catalog()["ingredients"] if i["slug"] == source["slug"])
    save(dict(action="edit", ingredient_id=uid, explanation="Edited", slug="changed"), 422)
    save(dict(action="edit", ingredient_id=uid, explanation="Edited"))
    alias = dict(action="add_alias", ingredient_id=uid, alias="Test synonym")
    save(alias)
    save(dict(alias, alias="TEST-SYNONYM"), 409)
    save(dict(alias, alias="E211"), 400)
    save(dict(alias, action="retire_alias"))
    save(dict(action="link", ingredient_id=uid, mapping=mapping), 409)
    save(dict(action="unlink", ingredient_id=uid, group=gid), 400)
    second = dict(mapping, group=snapshot["groups"][0]["group_id"])
    save(dict(action="link", ingredient_id=uid, mapping=second))
    save(dict(action="update_link", ingredient_id=uid, mapping=dict(second, certainty="probable")))
    save(dict(action="unlink", ingredient_id=uid, group=gid))
    details = dict(category=snapshot["categories"][0]["id"], concern=1)
    additive = dict(action="create", kind="additive", name="Fixture additive", explanation="Test",
                    slug="e9999_fixture", e_number="E9999", details=details)
    save(dict(additive, details=dict(details, concern=4)), 422)
    save(dict(additive, e_number="E123"), 400)
    save(additive)
    row = next(i for i in catalog()["ingredients"] if i["slug"] == additive["slug"])
    assert row["aliases"] == ["E9999"]
    save(dict(action="retire_alias", ingredient_id=row["ingredient_id"], alias="E9999"), 400)
    save(dict(action="edit", ingredient_id=row["ingredient_id"], explanation="Updated",
              details=dict(details, concern=2)))
    events = client.get(base + "/history", headers=headers).json()["items"]
    assert events[0]["actor_id"] == "admin:" + staff["user"]["user_id"]
    assert events[0]["new_data"]["concern_level"] == 2
    previous = client.get(base + "/history", headers=headers, params={"before": version}).json()
    assert previous["items"][0]["log_id"] < version
