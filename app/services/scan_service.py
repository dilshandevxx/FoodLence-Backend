"""Label analysis, persistence, safety evaluation, and Family Safety Matrix service."""
from __future__ import annotations

import time
import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.knowledge_base.allergen_engine import get_analyzer
from app.knowledge_base.exact_matcher import resolve_ingredients_by_slugs
from app.models.allergen import AllergenGroup
from app.models.inference_log import Scan, ScanIngredient, ScanMatch
from app.models.profile import Profile, ProfileAllergen
from app.schemas.analyze import (
    AnalyzeRequest,
    AnalyzeResponse,
    ProfileEvaluationSummary,
    SafetyFindingResponse,
    SafetyVerdict,
    ScannedIngredientBreakdown,
)
from app.schemas.ingredient import IngredientAllergenLink
from app.services.profile_service import get_default_profile_entity, get_profile_entity


def _build_finding_reason(
    canonical_name: str,
    allergen_name: str | None,
    certainty: str | None,
    is_precautionary: bool,
    is_additive_warning: bool,
) -> str:
    if is_additive_warning:
        return f"{canonical_name} is on this profile's avoided additives list."
    if is_precautionary and allergen_name:
        return f"Precautionary warning: label states product may contain traces of {allergen_name} ({canonical_name})."
    if certainty == "definite" and allergen_name:
        return f"{canonical_name} is a confirmed {allergen_name} allergen source."
    if certainty == "probable" and allergen_name:
        return f"{canonical_name} is commonly derived from {allergen_name}."
    if certainty == "possible" and allergen_name:
        return f"{canonical_name} may conceal or contain {allergen_name}."
    return f"{canonical_name} triggered a profile safety warning."


def evaluate_scan_for_profile(
    db: Session,
    scan_id: uuid.UUID,
    profile_id: uuid.UUID,
) -> tuple[SafetyVerdict, list[SafetyFindingResponse]]:
    """Run PostgreSQL's app.fn_evaluate_scan & app.fn_scan_safety and enrich findings."""
    rows = db.execute(
        text(
            """
            SELECT f.scan_ingredient_id,
                   f.detected_text,
                   f.ingredient_id,
                   f.slug,
                   f.canonical_name,
                   f.allergen_code,
                   f.certainty::text AS certainty,
                   f.is_precautionary,
                   f.finding::text AS finding,
                   ag.name AS allergen_name,
                   ia.source::text AS source,
                   pa.severity::text AS severity
              FROM app.fn_evaluate_scan(:scan_id, :profile_id) f
              LEFT JOIN kb.allergen_groups ag
                ON ag.code = f.allergen_code
              LEFT JOIN kb.ingredient_allergens ia
                ON ia.ingredient_id = f.ingredient_id
               AND ia.allergen_group_id = ag.allergen_group_id
              LEFT JOIN app.profile_allergens pa
                ON pa.profile_id = :profile_id
               AND pa.allergen_group_id = ag.allergen_group_id
            """
        ),
        {"scan_id": scan_id, "profile_id": profile_id},
    ).mappings().all()

    verdict_raw = db.execute(
        text("SELECT app.fn_scan_safety(:scan_id, :profile_id)::text"),
        {"scan_id": scan_id, "profile_id": profile_id},
    ).scalar_one()

    findings: list[SafetyFindingResponse] = []
    for r in rows:
        is_additive_warning = r["allergen_code"] is None
        findings.append(
            SafetyFindingResponse(
                scan_ingredient_id=r["scan_ingredient_id"],
                detected_text=r["detected_text"],
                ingredient_id=r["ingredient_id"],
                slug=r["slug"],
                canonical_name=r["canonical_name"],
                allergen_code=r["allergen_code"],
                allergen_name=r["allergen_name"],
                certainty=r["certainty"],
                source=r["source"],
                severity=r["severity"],
                is_precautionary=bool(r["is_precautionary"]),
                is_additive_warning=is_additive_warning,
                finding=r["finding"],
                reason=_build_finding_reason(
                    canonical_name=r["canonical_name"],
                    allergen_name=r["allergen_name"],
                    certainty=r["certainty"],
                    is_precautionary=bool(r["is_precautionary"]),
                    is_additive_warning=is_additive_warning,
                ),
            )
        )

    # Sort unsafe findings before caution findings for clearest UX
    findings.sort(key=lambda f: (0 if f.finding == "unsafe" else 1, f.canonical_name.lower()))
    return verdict_raw, findings


def get_scan_unmatched_count(db: Session, scan_id: uuid.UUID) -> int:
    return int(
        db.execute(
            text("SELECT app.fn_scan_unmatched_count(:scan_id)"),
            {"scan_id": scan_id},
        ).scalar_one()
    )


def evaluate_family_matrix(
    db: Session,
    user_id: uuid.UUID,
    scan_id: uuid.UUID,
) -> list[ProfileEvaluationSummary]:
    """Evaluate a persisted scan against every profile owned by the user without re-scanning."""
    profiles = db.execute(
        select(Profile)
        .where(Profile.user_id == user_id)
        .order_by(Profile.is_default.desc(), Profile.created_at.asc())
    ).scalars().all()

    matrix: list[ProfileEvaluationSummary] = []
    for profile in profiles:
        verdict, findings = evaluate_scan_for_profile(db, scan_id, profile.profile_id)
        flagged = list(
            dict.fromkeys(
                f.allergen_name or f.canonical_name
                for f in findings
            )
        )
        matrix.append(
            ProfileEvaluationSummary(
                profile_id=profile.profile_id,
                profile_name=profile.profile_name,
                is_default=profile.is_default,
                safety_result=verdict,
                flagged_allergens=flagged,
                findings_count=len(findings),
            )
        )
    return matrix


def build_ingredient_breakdowns(
    db: Session,
    scan_ingredients: list[ScanIngredient],
    findings: list[SafetyFindingResponse],
) -> tuple[list[ScannedIngredientBreakdown], list[str]]:
    """Build rich per-ingredient breakdown cards including KB provenance and status."""
    finding_by_si: dict[uuid.UUID, SafetyVerdict] = {}
    for f in findings:
        prev = finding_by_si.get(f.scan_ingredient_id)
        if prev != "unsafe":
            finding_by_si[f.scan_ingredient_id] = f.finding

    slugs = [
        m.ingredient.slug
        for si in scan_ingredients
        for m in si.matches
        if m.ingredient is not None
    ]
    resolved_map = resolve_ingredients_by_slugs(db, slugs)

    breakdowns: list[ScannedIngredientBreakdown] = []
    unmatched_names: list[str] = []

    for si in sorted(scan_ingredients, key=lambda x: x.position_index):
        if not si.matches:
            unmatched_names.append(si.detected_text)
            breakdowns.append(
                ScannedIngredientBreakdown(
                    scan_ingredient_id=si.scan_ingredient_id,
                    position_index=si.position_index,
                    detected_text=si.detected_text,
                    is_precautionary=si.is_precautionary,
                    matched=False,
                    status="unmatched",
                )
            )
            continue

        best_match = max(si.matches, key=lambda m: m.match_score)
        slug = best_match.ingredient.slug if best_match.ingredient else None
        res = resolved_map.get(slug) if slug else None
        status_val = finding_by_si.get(si.scan_ingredient_id, "safe")

        breakdowns.append(
            ScannedIngredientBreakdown(
                scan_ingredient_id=si.scan_ingredient_id,
                position_index=si.position_index,
                detected_text=si.detected_text,
                is_precautionary=si.is_precautionary,
                matched=True,
                ingredient_id=best_match.ingredient_id,
                slug=slug,
                canonical_name=res.canonical_name if res else (
                    best_match.ingredient.canonical_name if best_match.ingredient else si.detected_text
                ),
                ingredient_type=res.ingredient_type if res else None,
                explanation=res.explanation if res else None,
                e_number=res.e_number if res else None,
                additive_category=res.additive_category if res else None,
                concern_level=res.concern_level if res else None,
                match_method=best_match.match_method,
                match_score=round(float(best_match.match_score), 4),
                allergens=[IngredientAllergenLink(**a) for a in (res.allergens if res else [])],
                status=status_val,
            )
        )

    return breakdowns, unmatched_names


def analyze_and_save_scan(
    db: Session,
    user_id: uuid.UUID,
    payload: AnalyzeRequest,
) -> AnalyzeResponse:
    """Run full analysis pipeline, persist normalized scan rows, and evaluate safety."""
    started = time.perf_counter()

    # Resolve owned profile (specified or default)
    target_profile: Profile | None
    if payload.profile_id is not None:
        target_profile = get_profile_entity(db, user_id, payload.profile_id)
    else:
        target_profile = get_default_profile_entity(db, user_id)

    analyzer = get_analyzer()
    analysis = analyzer.analyze(db, payload.raw_ocr_text)

    scan = Scan(
        user_id=user_id,
        profile_id=target_profile.profile_id if target_profile else None,
        product_name=payload.product_name,
        raw_ocr_text=payload.raw_ocr_text,
        ocr_engine=payload.ocr_engine,
        ocr_confidence=payload.ocr_confidence,
        model_confidence=analysis.model_confidence,
        ml_model_version=analysis.ml_model_version,
        safety_result="safe",  # updated after DB evaluation below
        is_low_confidence=analysis.is_low_confidence,
        device_platform=payload.device_platform,
        status="completed",
    )
    db.add(scan)
    db.flush()

    for seg_out in analysis.segments:
        si = ScanIngredient(
            scan_id=scan.scan_id,
            position_index=seg_out.segment.position_index,
            nesting_depth=seg_out.segment.nesting_depth,
            detected_text=seg_out.segment.detected_text,
            is_precautionary=seg_out.segment.is_precautionary,
        )
        db.add(si)
        db.flush()

        seen_ing_ids: set[uuid.UUID] = set()
        for match in seg_out.matches:
            if match.ingredient_id in seen_ing_ids:
                continue
            seen_ing_ids.add(match.ingredient_id)
            db.add(
                ScanMatch(
                    scan_ingredient_id=si.scan_ingredient_id,
                    ingredient_id=match.ingredient_id,
                    match_method=match.match_method,
                    match_score=match.match_score,
                )
            )
    db.flush()

    unmatched_count = get_scan_unmatched_count(db, scan.scan_id)
    total_segments = len(analysis.segments)

    if target_profile is not None:
        verdict, findings = evaluate_scan_for_profile(db, scan.scan_id, target_profile.profile_id)
    else:
        verdict, findings = "safe", []

    # Fail-safe guardrail: if nothing could be matched at all, never report "safe"
    if verdict == "safe" and (total_segments == 0 or unmatched_count == total_segments):
        verdict = "caution"

    elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
    scan.safety_result = verdict
    scan.is_low_confidence = analysis.is_low_confidence or unmatched_count > 0
    scan.processing_ms = elapsed_ms

    db.commit()

    # Load scan ingredients with matched KB entries for response breakdown
    persisted_ingredients = db.execute(
        select(ScanIngredient)
        .options(selectinload(ScanIngredient.matches).selectinload(ScanMatch.ingredient))
        .where(ScanIngredient.scan_id == scan.scan_id)
        .order_by(ScanIngredient.position_index.asc())
    ).scalars().all()

    breakdowns, unmatched_names = build_ingredient_breakdowns(db, persisted_ingredients, findings)
    family_matrix = evaluate_family_matrix(db, user_id, scan.scan_id)

    return AnalyzeResponse(
        scan_id=scan.scan_id,
        profile_id=target_profile.profile_id if target_profile else None,
        profile_name=target_profile.profile_name if target_profile else None,
        product_name=scan.product_name,
        raw_ocr_text=scan.raw_ocr_text,
        safety_result=verdict,
        is_low_confidence=scan.is_low_confidence,
        model_confidence=scan.model_confidence,
        engine_mode=analysis.engine_mode,
        ml_model_version=scan.ml_model_version,
        processing_ms=elapsed_ms,
        scanned_at=scan.scanned_at,
        unmatched_count=unmatched_count,
        unmatched_ingredients=unmatched_names,
        findings=findings,
        ingredients=breakdowns,
        family_matrix=family_matrix,
    )
