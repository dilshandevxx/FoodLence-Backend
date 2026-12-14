"""Knowledge Base search, ingredient detail lookup, label parsing, and additive catalog."""
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import NotFoundError
from app.knowledge_base.allergen_engine import DeterministicKBAnalyzer
from app.knowledge_base.exact_matcher import (
    match_ingredient_text,
    resolve_ingredients_by_slugs,
)
from app.models.additive import AdditiveCategory, AdditiveDetail
from app.models.ingredient import Ingredient, IngredientAlias
from app.models.ingredient_allergen_map import IngredientAllergen
from app.schemas.ingredient import (
    AdditiveListResponse,
    IngredientAllergenLink,
    IngredientDetailResponse,
    IngredientParseResponse,
    IngredientSearchResponse,
    IngredientSummaryResponse,
    ParsedIngredientItem,
)


def _to_summary(
    ingredient: Ingredient,
    *,
    match_method: str | None = None,
    match_score: float | None = None,
) -> IngredientSummaryResponse:
    detail = ingredient.additive_detail
    allergens = [
        IngredientAllergenLink(
            code=link.allergen_group.code,
            name=link.allergen_group.name,
            certainty=link.certainty,
            source=link.source,
            note=link.note,
        )
        for link in sorted(
            ingredient.allergen_links,
            key=lambda l: l.allergen_group.display_order if l.allergen_group else 999,
        )
        if link.allergen_group is not None
    ]
    return IngredientSummaryResponse(
        ingredient_id=ingredient.ingredient_id,
        slug=ingredient.slug,
        canonical_name=ingredient.canonical_name,
        ingredient_type=ingredient.ingredient_type,
        explanation=ingredient.explanation,
        e_number=detail.e_number if detail else None,
        additive_category=detail.category.name if detail and detail.category else None,
        concern_level=detail.concern_level if detail else None,
        allergens=allergens,
        match_method=match_method,
        match_score=match_score,
    )


def _ingredient_full_query():
    return select(Ingredient).options(
        selectinload(Ingredient.additive_detail).selectinload(AdditiveDetail.category),
        selectinload(Ingredient.allergen_links).selectinload(IngredientAllergen.allergen_group),
        selectinload(Ingredient.aliases),
    )


def search_ingredients(
    db: Session,
    *,
    query: str = "",
    ingredient_type: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> IngredientSearchResponse:
    cleaned = query.strip()

    if not cleaned:
        base = select(Ingredient).where(Ingredient.is_active.is_(True))
        if ingredient_type:
            base = base.where(Ingredient.ingredient_type == ingredient_type)
        total = db.execute(select(func.count()).select_from(base.subquery())).scalar_one()
        rows = db.execute(
            _ingredient_full_query()
            .where(Ingredient.is_active.is_(True))
            .where(Ingredient.ingredient_type == ingredient_type if ingredient_type else True)
            .order_by(Ingredient.canonical_name.asc())
            .limit(limit)
            .offset(offset)
        ).scalars().all()
        return IngredientSearchResponse(
            query=cleaned,
            items=[_to_summary(row) for row in rows],
            total=int(total),
        )

    # 1. Exact / Alias / Fuzzy ranked hits from PostgreSQL kb.fn_match_ingredient
    ranked_hits = match_ingredient_text(
        db,
        cleaned,
        fuzzy_threshold=0.30,
        max_results=max(limit, 25),
    )
    hit_meta = {h.slug: (h.match_method, h.match_score) for h in ranked_hits}

    # 2. Substring / prefix matches across canonical_name, slug, E-number, and aliases
    pattern = f"%{cleaned}%"
    like_stmt = (
        _ingredient_full_query()
        .outerjoin(AdditiveDetail, AdditiveDetail.ingredient_id == Ingredient.ingredient_id)
        .outerjoin(
            IngredientAlias,
            (IngredientAlias.ingredient_id == Ingredient.ingredient_id)
            & (IngredientAlias.is_active.is_(True)),
        )
        .where(Ingredient.is_active.is_(True))
        .where(
            or_(
                Ingredient.canonical_name.ilike(pattern),
                Ingredient.slug.ilike(pattern),
                AdditiveDetail.e_number.ilike(pattern),
                IngredientAlias.alias_text.ilike(pattern),
            )
        )
        .distinct()
    )
    if ingredient_type:
        like_stmt = like_stmt.where(Ingredient.ingredient_type == ingredient_type)

    like_rows = db.execute(like_stmt.limit(50)).scalars().unique().all()

    # Load full ORM objects for ranked slugs not already in like_rows
    by_slug = {row.slug: row for row in like_rows}
    missing_slugs = [s for s in hit_meta.keys() if s not in by_slug]
    if missing_slugs:
        extra_stmt = _ingredient_full_query().where(
            Ingredient.slug.in_(missing_slugs),
            Ingredient.is_active.is_(True),
        )
        if ingredient_type:
            extra_stmt = extra_stmt.where(Ingredient.ingredient_type == ingredient_type)
        for row in db.execute(extra_stmt).scalars().unique().all():
            by_slug[row.slug] = row

    # Order: kb.fn_match_ingredient ranked order first, then alphabetical substring matches
    ordered_slugs: list[str] = []
    for h in ranked_hits:
        if h.slug in by_slug and h.slug not in ordered_slugs:
            ordered_slugs.append(h.slug)
    for row in sorted(like_rows, key=lambda r: r.canonical_name.lower()):
        if row.slug not in ordered_slugs:
            ordered_slugs.append(row.slug)

    total = len(ordered_slugs)
    page_slugs = ordered_slugs[offset : offset + limit]
    items = [
        _to_summary(
            by_slug[slug],
            match_method=hit_meta.get(slug, (None, None))[0],
            match_score=hit_meta.get(slug, (None, None))[1],
        )
        for slug in page_slugs
    ]
    return IngredientSearchResponse(query=cleaned, items=items, total=total)


def get_ingredient_detail(db: Session, identifier: str) -> IngredientDetailResponse:
    cleaned = identifier.strip()
    if not cleaned:
        raise NotFoundError(message="Ingredient not found.", code="INGREDIENT_NOT_FOUND")

    # Try exact slug first
    ing = db.execute(
        _ingredient_full_query().where(
            Ingredient.slug == cleaned.lower(),
            Ingredient.is_active.is_(True),
        )
    ).scalar_one_or_none()

    # Fallback: resolve by name / alias / E-number via kb.fn_match_ingredient
    if ing is None:
        hits = match_ingredient_text(db, cleaned, fuzzy_threshold=0.40, max_results=1)
        if hits:
            ing = db.execute(
                _ingredient_full_query().where(
                    Ingredient.ingredient_id == hits[0].ingredient_id,
                    Ingredient.is_active.is_(True),
                )
            ).scalar_one_or_none()

    if ing is None:
        raise NotFoundError(
            message=f"Ingredient '{cleaned}' was not found in the knowledge base.",
            code="INGREDIENT_NOT_FOUND",
        )

    summary = _to_summary(ing)
    active_aliases = sorted(
        {a.alias_text for a in ing.aliases if a.is_active},
        key=str.lower,
    )
    return IngredientDetailResponse(**summary.model_dump(), aliases=active_aliases)


def parse_raw_ingredients(db: Session, raw_text: str) -> IngredientParseResponse:
    analyzer = DeterministicKBAnalyzer()
    analysis = analyzer.analyze(db, raw_text)

    slugs = [m.slug for seg in analysis.segments for m in seg.matches]
    resolved = resolve_ingredients_by_slugs(db, slugs)

    items: list[ParsedIngredientItem] = []
    matched_count = 0
    for seg_out in analysis.segments:
        if seg_out.matches:
            best = seg_out.matches[0]
            res = resolved.get(best.slug)
            matched_count += 1
            summary = (
                IngredientSummaryResponse(
                    ingredient_id=res.ingredient_id,
                    slug=res.slug,
                    canonical_name=res.canonical_name,
                    ingredient_type=res.ingredient_type,
                    explanation=res.explanation,
                    e_number=res.e_number,
                    additive_category=res.additive_category,
                    concern_level=res.concern_level,
                    allergens=[IngredientAllergenLink(**a) for a in res.allergens],
                    match_method=best.match_method,
                    match_score=best.match_score,
                )
                if res
                else None
            )
            items.append(
                ParsedIngredientItem(
                    detected_text=seg_out.segment.detected_text,
                    is_precautionary=seg_out.segment.is_precautionary,
                    matched=summary is not None,
                    ingredient=summary,
                )
            )
        else:
            items.append(
                ParsedIngredientItem(
                    detected_text=seg_out.segment.detected_text,
                    is_precautionary=seg_out.segment.is_precautionary,
                    matched=False,
                    ingredient=None,
                )
            )

    return IngredientParseResponse(
        items=items,
        matched_count=matched_count,
        unmatched_count=len(items) - matched_count,
    )


def list_additives(
    db: Session,
    *,
    query: str = "",
    category_code: str | None = None,
    limit: int = 30,
    offset: int = 0,
) -> AdditiveListResponse:
    stmt = (
        _ingredient_full_query()
        .join(AdditiveDetail, AdditiveDetail.ingredient_id == Ingredient.ingredient_id)
        .join(
            AdditiveCategory,
            AdditiveCategory.additive_category_id == AdditiveDetail.additive_category_id,
        )
        .where(Ingredient.is_active.is_(True), Ingredient.ingredient_type == "additive")
    )
    if category_code:
        stmt = stmt.where(AdditiveCategory.code == category_code.strip().upper())
    if query.strip():
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                Ingredient.canonical_name.ilike(pattern),
                AdditiveDetail.e_number.ilike(pattern),
                AdditiveCategory.name.ilike(pattern),
            )
        )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.execute(count_stmt).scalar_one()

    rows = db.execute(
        stmt.order_by(AdditiveDetail.e_number.asc().nulls_last(), Ingredient.canonical_name.asc())
        .limit(limit)
        .offset(offset)
    ).scalars().unique().all()

    return AdditiveListResponse(
        items=[_to_summary(row) for row in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )
