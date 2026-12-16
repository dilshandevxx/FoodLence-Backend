"""Staff console operations. Mobile scans do not depend on this router."""
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.deps import get_authenticated_account
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ServiceUnavailableError
from app.db.session import get_db
from app.models.user import User
from app.services.admin_metrics import activity
from app.services.prediction_monitor import prediction_report


def require_admin(response: Response, user: User = Depends(get_authenticated_account)) -> User:
    if not user.has_only_role("ADMIN"):
        raise ForbiddenError("Administrator access required.")
    response.headers["Cache-Control"] = "no-store"
    return user


router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


@router.get("/predictions")
def predictions(
    days: int = Query(7, ge=1, le=30),
    version: str | None = Query(None, max_length=128),
    kind: Literal["all", "unmatched", "low"] = "all",
    page: int = Query(1, ge=1, le=100000),
    db: Session = Depends(get_db),
):
    """Read recorded outcomes only. Unresolved segments are not verified errors."""
    return prediction_report(db, days, version, kind, page)


@router.get("/overview")
def overview(days: int = Query(7, ge=1, le=30), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    users = db.execute(text("""
        SELECT count(*) AS total, count(*) FILTER (WHERE is_active) AS active
        FROM app.users
    """)).mappings().one()
    counts = db.execute(text("""
        SELECT (scanned_at AT TIME ZONE 'UTC')::date AS day, count(*) AS scans,
               count(*) FILTER (WHERE safety_result = 'safe') AS safe,
               count(*) FILTER (WHERE safety_result = 'caution') AS caution,
               count(*) FILTER (WHERE safety_result = 'unsafe') AS unsafe,
               count(*) FILTER (WHERE is_low_confidence) AS low_confidence
        FROM app.scans
        WHERE status = 'completed' AND scanned_at BETWEEN :start AND :now
        GROUP BY 1
    """), {"start": start, "now": now}).mappings()
    by_day = {row.day: dict(row) for row in counts}
    daily = []
    for i in range(days):
        day = start.date() + timedelta(days=i)
        daily.append(by_day.get(day, dict(day=day, scans=0, safe=0, caution=0,
                                         unsafe=0, low_confidence=0)))
    return {"as_of": now, "users": dict(users), "daily": daily, **activity(db, start, now, days)}


class UserSearch(BaseModel):
    query: str = Field("", max_length=150)
    page: int = Field(1, ge=1, le=1000000)


@router.post("/users/search")
def search_users(filters: UserSearch, db: Session = Depends(get_db)):
    # Keep search terms out of URL logs. Fetch one extra row for pagination.
    rows = db.execute(text("""
        SELECT u.user_id, u.display_name, left(u.email::text, 1) || '***@' ||
               split_part(u.email::text, '@', 2) AS email, u.is_active, u.created_at,
               EXISTS (SELECT FROM app.user_roles ur JOIN app.roles r USING (role_id)
                       WHERE ur.user_id = u.user_id AND r.code = 'ADMIN') AS is_admin,
               (SELECT count(*) FROM app.scans s
                WHERE s.user_id = u.user_id AND s.status = 'completed') AS scans
        FROM app.users u
        WHERE strpos(lower(u.email::text), lower(:term)) > 0
           OR strpos(lower(u.display_name), lower(:term)) > 0
        ORDER BY u.created_at DESC, u.user_id
        LIMIT 21 OFFSET :skip
    """), {"term": filters.query.strip(), "skip": (filters.page - 1) * 20}).mappings().all()
    return {"items": [dict(row) for row in rows[:20]], "has_more": len(rows) > 20}


class AccountChange(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    active: StrictBool
    reason: str = Field(min_length=5, max_length=300)
    confirmed: StrictBool
    version: int = Field(ge=0)


def require_history(db: Session) -> None:
    if not db.scalar(text("SELECT to_regclass('audit.account_events') IS NOT NULL")):
        raise ServiceUnavailableError("Apply the account history migration first.")


@router.get("/users/{user_id}")
def user_details(user_id: UUID, db: Session = Depends(get_db)):
    require_history(db)
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Unknown account.")
    history = db.execute(text("""
        SELECT e.event_id, e.changed_at, e.is_active, e.reason, a.display_name AS actor
        FROM audit.account_events e LEFT JOIN app.users a ON a.user_id = e.actor_id
        WHERE e.account_id = :id ORDER BY e.event_id DESC LIMIT 20
    """), {"id": user_id}).mappings().all()
    usage = db.execute(text("""
        SELECT count(*) AS scans, max(scanned_at) AS last_scan
        FROM app.scans WHERE user_id = :id AND status = 'completed'
    """), {"id": user_id}).mappings().one()
    return {
        "user_id": user_id, "display_name": user.display_name, "created_at": user.created_at,
        "is_active": user.is_active, "manageable": user.has_only_role("USER"),
        "history": [dict(row) for row in history], "version": history[0].event_id if history else 0,
        **dict(usage),
    }


@router.post("/users/{user_id}/status")
def change_status(user_id: UUID, change: AccountChange,
                  actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    require_history(db)
    if actor.user_id == user_id:
        raise ForbiddenError("You cannot change your own access.")
    user = db.get(User, user_id, with_for_update=True)
    if user is None:
        raise NotFoundError("Unknown account.")
    if not user.has_only_role("USER"):
        raise ForbiddenError("Only mobile accounts can be managed.")
    version = db.scalar(text("""
        SELECT coalesce(max(event_id), 0) FROM audit.account_events WHERE account_id = :id
    """), {"id": user_id})
    if not change.confirmed or version != change.version or change.active == user.is_active:
        raise ConflictError("Refresh the account and confirm the requested change.")
    user.is_active = change.active
    if not change.active:
        db.execute(text("""
            UPDATE app.refresh_tokens SET revoked_at = clock_timestamp()
            WHERE user_id = :id AND revoked_at IS NULL
        """), {"id": user_id})
    db.execute(text("""
        INSERT INTO audit.account_events (actor_id, account_id, is_active, reason)
        VALUES (:actor, :id, :active, :reason)
    """), {"actor": actor.user_id, "id": user_id, "active": change.active, "reason": change.reason})
    db.commit()
    return {"user_id": user_id, "is_active": change.active}
