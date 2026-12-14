"""Scan history, multi-profile re-evaluation, and safety analytics endpoints (/api/v1/history)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.analyze import ProfileEvaluationSummary
from app.schemas.history import (
    HistoryStatsResponse,
    ReEvaluateResponse,
    ScanDetailResponse,
    ScanHistoryListResponse,
)
from app.services import history_service, scan_service

router = APIRouter(prefix="/history", tags=["Scan History"])


@router.get("", response_model=ScanHistoryListResponse)
def list_history(
    verdict: str | None = Query(default=None, pattern="^(safe|caution|unsafe)$"),
    q: str | None = Query(default=None, max_length=150),
    profile_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScanHistoryListResponse:
    """List paginated scan history belonging exclusively to the authenticated user."""
    return history_service.list_scan_history(
        db,
        current_user.user_id,
        verdict=verdict,
        search=q,
        profile_id=profile_id,
        limit=limit,
        offset=offset,
    )


@router.get("/stats", response_model=HistoryStatsResponse)
def get_history_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HistoryStatsResponse:
    """Aggregate personal scan counts and most frequently triggered allergens."""
    return history_service.get_history_stats(db, current_user.user_id)


@router.get("/{scan_id}", response_model=ScanDetailResponse)
def get_scan_detail(
    scan_id: uuid.UUID,
    profile_id: uuid.UUID | None = Query(
        default=None,
        description="Optional owned profile_id to evaluate this scan against.",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScanDetailResponse:
    """Retrieve complete scan breakdown, findings, and Family Safety Matrix."""
    return history_service.get_scan_detail(
        db,
        current_user.user_id,
        scan_id,
        profile_id=profile_id,
    )


@router.post("/{scan_id}/evaluate", response_model=ReEvaluateResponse)
def re_evaluate_scan(
    scan_id: uuid.UUID,
    profile_id: uuid.UUID = Query(..., description="Owned profile ID to re-evaluate against."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReEvaluateResponse:
    """Re-evaluate an existing scan against another owned profile without re-scanning."""
    return history_service.re_evaluate_scan(db, current_user.user_id, scan_id, profile_id)


@router.get("/{scan_id}/evaluate-all", response_model=list[ProfileEvaluationSummary])
def evaluate_scan_for_all_profiles(
    scan_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProfileEvaluationSummary]:
    """Viva Bonus: Evaluate a single scan across all of the user's family profiles."""
    # Enforce scan ownership first
    history_service.get_scan_detail(db, current_user.user_id, scan_id)
    return scan_service.evaluate_family_matrix(db, current_user.user_id, scan_id)


@router.delete("/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scan(
    scan_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Permanently delete a scan owned by the authenticated user."""
    history_service.delete_scan(db, current_user.user_id, scan_id)
