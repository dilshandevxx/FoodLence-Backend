"""Review user-reported ingredient predictions."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.endpoints.admin import require_admin
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.user import User
from app.schemas.feedback import FeedbackPage, FeedbackReview

router = APIRouter(prefix="/admin/feedback", tags=["Admin"], dependencies=[Depends(require_admin)])


@router.get("", response_model=FeedbackPage)
def queue(status: str = Query("pending", pattern="^(pending|accepted|rejected|all)$"),
          page: int = Query(1, ge=1, le=100000), db: Session = Depends(get_db)):
    counts = db.execute(text("""
        SELECT count(*) FILTER (WHERE status='pending') pending,
               count(*) FILTER (WHERE status='accepted') accepted,
               count(*) FILTER (WHERE status='rejected') rejected FROM app.prediction_feedback
    """)).mappings().one()
    items = db.execute(text("""
        SELECT f.feedback_id,f.created_at,f.report,f.status,f.review_reason,f.reviewed_at,
               u.display_name AS reporter,si.scan_ingredient_id,si.detected_text,
               si.is_precautionary,s.scan_id,s.scanned_at,s.ml_model_version,
               i.ingredient_id,i.slug,i.canonical_name AS prediction
        FROM app.prediction_feedback f
        JOIN app.users u ON u.user_id=f.user_id
        JOIN app.scan_ingredients si USING(scan_ingredient_id)
        JOIN app.scans s USING(scan_id)
        LEFT JOIN LATERAL (
          SELECT sm.ingredient_id FROM app.scan_matches sm
          WHERE sm.scan_ingredient_id=si.scan_ingredient_id
          ORDER BY sm.match_score DESC,sm.ingredient_id LIMIT 1
        ) best ON true
        LEFT JOIN kb.ingredients i ON i.ingredient_id=best.ingredient_id
        WHERE CAST(:status AS text)='all' OR f.status=:status
        ORDER BY (f.status='pending') DESC,f.created_at DESC,f.feedback_id
        LIMIT 21 OFFSET :skip
    """), {"status": status, "skip": (page-1)*20}).mappings().all()
    safe = [dict(r) for r in items[:20]]
    for item in safe:
        item["reporter"] = item["reporter"] or "Deleted user"
        # Feedback contains a short mention only, never the full label text.
        if len(item["detected_text"]) > 80:
            item["detected_text"] = item["detected_text"][:77] + "…"
    return {"items": safe, "page": page, "has_more": len(items)>20,
            "counts": dict(counts)}


@router.post("/{feedback_id}/review")
def review(feedback_id: UUID, decision: FeedbackReview,
           reviewer: User = Depends(require_admin), db: Session = Depends(get_db)):
    if decision.accepted != (decision.corrected_ingredient_id is not None):
        raise ConflictError("An accepted report needs a corrected ingredient. A rejected report cannot have one.")
    corrected = decision.corrected_ingredient_id
    row = db.execute(text("""
        UPDATE app.prediction_feedback SET status=:status,
          corrected_ingredient_id=:corrected, reviewer_id=:reviewer,
          reviewed_at=clock_timestamp(), review_reason=:reason
        WHERE feedback_id=:id AND status='pending'
          AND (:corrected IS NULL OR EXISTS(
              SELECT FROM kb.ingredients WHERE ingredient_id=:corrected AND is_active))
        RETURNING feedback_id
    """), {"status": "accepted" if decision.accepted else "rejected",
           "corrected": corrected, "reviewer": reviewer.user_id,
           "reason": decision.reason, "id": feedback_id}).first()
    if row is None:
        exists = db.scalar(text("SELECT EXISTS(SELECT FROM app.prediction_feedback WHERE feedback_id=:id)"),
                           {"id": feedback_id})
        if not exists:
            raise NotFoundError("Feedback item not found.")
        raise ConflictError("This report has already been reviewed or the correction is inactive.")
    db.commit()
    return {"feedback_id": feedback_id, "status": "accepted" if decision.accepted else "rejected"}
