"""Deterministic PostgreSQL Knowledge Base matching and resolution helpers."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(slots=True)
class KBMatchResult:
    ingredient_id: uuid.UUID
    slug: str
    canonical_name: str
    match_method: str  # 'exact' | 'alias' | 'fuzzy' | 'model'
    match_score: float


@dataclass(slots=True)
class ResolvedIngredient:
    ingredient_id: uuid.UUID
    slug: str
    canonical_name: str
    ingredient_type: str
    explanation: str | None
    allergens: list[dict[str, Any]] = field(default_factory=list)
    e_number: str | None = None
    additive_category: str | None = None
    concern_level: int | None = None


def match_ingredient_text(
    db: Session,
    raw_text: str,
    *,
    fuzzy_threshold: float = 0.45,
    max_results: int = 5,
) -> list[KBMatchResult]:
    """Run PostgreSQL's 3-stage matcher (exact -> curated alias/E-number -> pg_trgm fuzzy)."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return []

    rows = db.execute(
        text(
            """
            SELECT ingredient_id, slug, canonical_name, match_method::text, match_score
              FROM kb.fn_match_ingredient(
                  CAST(:raw_text AS text),
                  CAST(:fuzzy_threshold AS real),
                  CAST(:max_results AS integer)
              )
            """
        ),
        {
            "raw_text": cleaned,
            "fuzzy_threshold": float(fuzzy_threshold),
            "max_results": int(max_results),
        },
    ).mappings().all()

    return [
        KBMatchResult(
            ingredient_id=row["ingredient_id"],
            slug=row["slug"],
            canonical_name=row["canonical_name"],
            match_method=row["match_method"],
            match_score=round(float(row["match_score"]), 4),
        )
        for row in rows
    ]


def resolve_ingredients_by_slugs(
    db: Session,
    slugs: list[str],
) -> dict[str, ResolvedIngredient]:
    """Resolve ingredient slugs into full allergen, additive, and explanation payloads."""
    unique_slugs = list(dict.fromkeys(s for s in slugs if s))
    if not unique_slugs:
        return {}

    rows = db.execute(
        text(
            """
            SELECT ingredient_id,
                   slug,
                   canonical_name,
                   ingredient_type::text,
                   explanation,
                   allergens,
                   e_number,
                   additive_category,
                   concern_level
              FROM kb.fn_resolve_ingredients(:slugs)
            """
        ),
        {"slugs": unique_slugs},
    ).mappings().all()

    resolved: dict[str, ResolvedIngredient] = {}
    for row in rows:
        item = ResolvedIngredient(
            ingredient_id=row["ingredient_id"],
            slug=row["slug"],
            canonical_name=row["canonical_name"],
            ingredient_type=row["ingredient_type"],
            explanation=row["explanation"],
            allergens=list(row["allergens"] or []),
            e_number=row["e_number"],
            additive_category=row["additive_category"],
            concern_level=row["concern_level"],
        )
        resolved[item.slug] = item
    return resolved
