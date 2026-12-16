"""Administrator-only access to the existing knowledge base."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.admin import require_admin
from app.core.exceptions import BadRequestError, ConflictError
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin_kb import KnowledgeChange
from app.services import admin_kb

router = APIRouter(prefix="/admin/kb", tags=["Admin"], dependencies=[Depends(require_admin)])


@router.get("")
def catalog(db: Session = Depends(get_db)):
    return admin_kb.catalog(db)


@router.get("/history")
def history(before: int | None = Query(None, gt=0, le=9223372036854775807),
            db: Session = Depends(get_db)):
    return admin_kb.history(db, before)


@router.post("/changes")
def change(payload: KnowledgeChange, actor: User = Depends(require_admin),
           db: Session = Depends(get_db)):
    if not payload.confirmed:
        raise BadRequestError("Confirm the change before saving.")
    try:
        # Serialize dashboard edits, including cross-table alias/name checks.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext('foodlence.kb.admin'))"))
        if payload.version != admin_kb.version(db):
            raise ConflictError("The catalog changed. Reload and check the latest record.")
        db.execute(text("SELECT set_config('app.actor', :actor, true)"),
                   {"actor": "admin:" + str(actor.user_id)})
        admin_kb.apply_change(db, payload.change)
        new_version = admin_kb.version(db)
        if new_version <= payload.version:
            raise ConflictError("No audit entry was created. Change cancelled.")
        db.commit()
        return {"version": new_version}
    except DBAPIError as exc:
        db.rollback()
        code = getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)
        if code == "23505":
            raise ConflictError("Duplicate slug, code, alias, name or mapping.") from exc
        if code in {"23503", "23514", "23502", "P0001", "22001"}:
            raise BadRequestError("Check names, codes, categories and related records.") from exc
        raise
    except Exception:
        db.rollback()
        raise
