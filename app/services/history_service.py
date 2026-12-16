"""User-scoped scan history, re-evaluation, deletion, and safety analytics service."""
from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import NotFoundError
from app.models.inference_log import Scan, ScanIngredient, ScanMatch
from app.models.profile import Profile
from app.schemas.history import (
    HistoryStatsResponse,
    ReEvaluateResponse,
    ScanDetailResponse,
    ScanHistoryItem,
    ScanHistoryListResponse,
    TopAllergenStat,
)
from app.services.profile_service import get_default_profile_entity, get_profile_entity
from app.services.scan_service import (
    build_ingredient_breakdowns,
    evaluate_family_matrix,
    evaluate_scan_for_profile,
    get_scan_unmatched_count,
)


def list_scan_history(
    db: Session,
    user_id: uuid.UUID,
    *,
    verdict: str | None = None,
    search: str | None = None,
    profile_id: uuid.UUID | None = None,
    limit: int = 20,
    offset: int = 0,
) -> ScanHistoryListResponse:
    """Return paginated scan history records scoped to the given user."""
    base = select(Scan).where(Scan.user_id == user_id)

    if verdict and verdict.lower() in ("safe", "caution", "unsafe"):
        base = base.where(Scan.safety_result == verdict.lower())
    if profile_id is not None:
        base = base.where(Scan.profile_id == profile_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        base = base.where(
            or_(
                Scan.product_name.ilike(pattern),
                Scan.raw_ocr_text.ilike(pattern),
            )
        )

    total = db.execute(select(func.count()).select_from(base.subquery())).scalar_one()

    scans = db.execute(
        base.options(selectinload(Scan.ingredients).selectinload(ScanIngredient.matches))
        .order_by(Scan.scanned_at.desc())
        .limit(limit)
        .offset(offset)
    ).scalars().unique().all()

    profile_ids = {s.profile_id for s in scans if s.profile_id is not None}
    profile_names: dict[uuid.UUID, str] = {}
    if profile_ids:
        rows = db.execute(
            select(Profile.profile_id, Profile.profile_name).where(
                Profile.profile_id.in_(profile_ids),
                Profile.user_id == user_id,
            )
        ).all()
        profile_names = {pid: name for pid, name in rows}

    items: list[ScanHistoryItem] = []
    for s in scans:
        ing_count = len(s.ingredients)
        unmatched = sum(1 for si in s.ingredients if len(si.matches) == 0)
        flagged_count = 0
        if s.profile_id is not None:
            _, findings = evaluate_scan_for_profile(db, s.scan_id, s.profile_id)
            flagged_count = len(findings)

        preview = (s.raw_ocr_text or "").replace("\n", " ").strip()
        if len(preview) > 140:
            preview = preview[:137] + "..."

        items.append(
            ScanHistoryItem(
                scan_id=s.scan_id,
                profile_id=s.profile_id,
                profile_name=profile_names.get(s.profile_id) if s.profile_id else None,
                product_name=s.product_name or "Scanned Product",
                raw_ocr_text_preview=preview,
                safety_result=s.safety_result or "caution",
                is_low_confidence=s.is_low_confidence,
                ocr_engine=s.ocr_engine,
                processing_ms=s.processing_ms,
                ingredient_count=ing_count,
                flagged_count=flagged_count,
                unmatched_count=unmatched,
                scanned_at=s.scanned_at,
            )
        )

    return ScanHistoryListResponse(
        items=items,
        total=int(total),
        limit=limit,
        offset=offset,
    )


def _get_owned_scan(db: Session, user_id: uuid.UUID, scan_id: uuid.UUID) -> Scan:
    scan = db.execute(
        select(Scan)
        .options(
            selectinload(Scan.ingredients)
            .selectinload(ScanIngredient.matches)
            .selectinload(ScanMatch.ingredient)
        )
        .where(Scan.scan_id == scan_id, Scan.user_id == user_id)
    ).scalar_one_or_none()
    if scan is None:
        raise NotFoundError(message="Scan record not found.", code="SCAN_NOT_FOUND")
    return scan


def get_scan_detail(
    db: Session,
    user_id: uuid.UUID,
    scan_id: uuid.UUID,
    profile_id: uuid.UUID | None = None,
) -> ScanDetailResponse:
    """Load full scan details, ingredient breakdowns, and family matrix evaluation."""
    scan = _get_owned_scan(db, user_id, scan_id)

    target_profile: Profile | None = None
    if profile_id is not None:
        target_profile = get_profile_entity(db, user_id, profile_id)
    elif scan.profile_id is not None:
        target_profile = db.execute(
            select(Profile).where(
                Profile.profile_id == scan.profile_id,
                Profile.user_id == user_id,
            )
        ).scalar_one_or_none()
    if target_profile is None:
        target_profile = get_default_profile_entity(db, user_id)

    if target_profile is not None:
        verdict, findings = evaluate_scan_for_profile(db, scan.scan_id, target_profile.profile_id)
    else:
        verdict, findings = (scan.safety_result or "caution"), []

    unmatched_count = get_scan_unmatched_count(db, scan.scan_id)
    if verdict == "safe" and (len(scan.ingredients) == 0 or unmatched_count == len(scan.ingredients)):
        verdict = "caution"

    breakdowns, unmatched_names = build_ingredient_breakdowns(db, scan.ingredients, findings)
    family_matrix = evaluate_family_matrix(db, user_id, scan.scan_id)

    return ScanDetailResponse(
        scan_id=scan.scan_id,
        profile_id=target_profile.profile_id if target_profile else None,
        profile_name=target_profile.profile_name if target_profile else None,
        product_name=scan.product_name,
        raw_ocr_text=scan.raw_ocr_text,
        safety_result=verdict,
        is_low_confidence=scan.is_low_confidence,
        model_confidence=scan.model_confidence,
        ml_model_version=scan.ml_model_version,
        ocr_engine=scan.ocr_engine,
        processing_ms=scan.processing_ms,
        scanned_at=scan.scanned_at,
        unmatched_count=unmatched_count,
        unmatched_ingredients=unmatched_names,
        findings=findings,
        ingredients=breakdowns,
        family_matrix=family_matrix,
    )


def re_evaluate_scan(
    db: Session,
    user_id: uuid.UUID,
    scan_id: uuid.UUID,
    profile_id: uuid.UUID,
) -> ReEvaluateResponse:
    """Re-evaluate a persisted scan against another profile owned by the user."""
    scan = _get_owned_scan(db, user_id, scan_id)
    profile = get_profile_entity(db, user_id, profile_id)

    verdict, findings = evaluate_scan_for_profile(db, scan.scan_id, profile.profile_id)
    unmatched_count = get_scan_unmatched_count(db, scan.scan_id)
    if verdict == "safe" and (len(scan.ingredients) == 0 or unmatched_count == len(scan.ingredients)):
        verdict = "caution"

    return ReEvaluateResponse(
        scan_id=scan.scan_id,
        profile_id=profile.profile_id,
        profile_name=profile.profile_name,
        safety_result=verdict,
        unmatched_count=unmatched_count,
        findings=findings,
    )


def delete_scan(db: Session, user_id: uuid.UUID, scan_id: uuid.UUID) -> None:
    """Delete a persisted scan record owned by the given user."""
    scan = _get_owned_scan(db, user_id, scan_id)
    db.delete(scan)
    db.commit()


def get_history_stats(db: Session, user_id: uuid.UUID) -> HistoryStatsResponse:
    """Compute personal safety breakdown and top triggered allergens via SQL aggregation."""
    counts = db.execute(
        text(
            """
            SELECT count(*)::int AS total,
                   count(*) FILTER (WHERE safety_result = 'safe')::int AS safe_count,
                   count(*) FILTER (WHERE safety_result = 'caution')::int AS caution_count,
                   count(*) FILTER (WHERE safety_result = 'unsafe')::int AS unsafe_count
              FROM app.scans
             WHERE user_id = :user_id
            """
        ),
        {"user_id": user_id},
    ).mappings().one()

    top_rows = db.execute(
        text(
            """
            SELECT ag.code,
                   ag.name,
                   count(DISTINCT s.scan_id)::int AS hit_count
              FROM app.scans s
              JOIN app.scan_ingredients si ON si.scan_id = s.scan_id
              JOIN app.scan_matches sm ON sm.scan_ingredient_id = si.scan_ingredient_id
              JOIN kb.ingredient_allergens ia ON ia.ingredient_id = sm.ingredient_id
              JOIN kb.allergen_groups ag ON ag.allergen_group_id = ia.allergen_group_id
              JOIN app.profile_allergens pa
                ON pa.profile_id = s.profile_id
               AND pa.allergen_group_id = ia.allergen_group_id
             WHERE s.user_id = :user_id
             GROUP BY ag.code, ag.name
             ORDER BY hit_count DESC, ag.name ASC
             LIMIT 5
            """
        ),
        {"user_id": user_id},
    ).mappings().all()

    return HistoryStatsResponse(
        total_scans=int(counts["total"]),
        safe_count=int(counts["safe_count"]),
        caution_count=int(counts["caution_count"]),
        unsafe_count=int(counts["unsafe_count"]),
        top_triggered_allergens=[
            TopAllergenStat(code=r["code"], name=r["name"], count=int(r["hit_count"]))
            for r in top_rows
        ],
    )
