"""Exercise staff access against a temporary, rolled-back account."""
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import engine, get_db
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


def test_admin_permissions_and_search(client, staff_db):
    path = "/api/v1/admin"
    email = make_test_email("staff")
    assert client.get(path + "/overview").status_code == 401
    account = client.post("/api/v1/auth/register", json={
        "email": email, "password": "StrongPassword123!", "display_name": "Staff Test",
    })
    assert account.status_code == 201
    headers = {"Authorization": "Bearer " + account.json()["tokens"]["access_token"]}

    def search():
        return client.post(path + "/users/search", headers=headers, json={"query": email})

    assert search().status_code == 403
    assert client.get(path + "/overview", headers=headers).status_code == 403
    staff_db.execute(text("""
        INSERT INTO app.user_roles (user_id, role_id)
        SELECT user_id, role_id FROM app.users CROSS JOIN app.roles
        WHERE email = :email AND code = 'ADMIN'
    """), {"email": email})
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
    staff_db.execute(text("""
        DELETE FROM app.user_roles WHERE user_id = (SELECT user_id FROM app.users WHERE email=:email)
        AND role_id = (SELECT role_id FROM app.roles WHERE code='ADMIN')
    """), {"email": email})
    assert search().status_code == 403
