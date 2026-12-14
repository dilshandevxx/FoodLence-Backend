"""Label analysis endpoint (/api/v1/analyze)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, rate_limit_analyze
from app.db.session import get_db
from app.models.user import User
from app.schemas.analyze import AnalyzeRequest, AnalyzeResponse
from app.services import scan_service

router = APIRouter(tags=["Label Analysis"])


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_analyze)],
)
def analyze_label(
    payload: AnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyzeResponse:
    """Segment, match, persist, and evaluate a food label against the user's profile(s)."""
    return scan_service.analyze_and_save_scan(db, current_user.user_id, payload)
