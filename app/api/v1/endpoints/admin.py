"""Read-only operations for the FoodLence staff console."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.models.user import User


def require_admin(response: Response, user: User = Depends(get_current_user)) -> None:
    if not any(link.role.code == "ADMIN" for link in user.role_links):
        raise ForbiddenError("Administrator access required.")
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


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
    return {"as_of": now, "users": dict(users), "daily": daily}


class UserSearch(BaseModel):
    query: str = Field("", max_length=150)
    page: int = Field(1, ge=1, le=1000000)


@router.post("/users/search")
def search_users(filters: UserSearch, db: Session = Depends(get_db)):
    # Keep search terms out of URL logs. Fetch one extra row for pagination.
    rows = db.execute(text("""
        SELECT u.display_name, left(u.email::text, 1) || '***@' ||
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
