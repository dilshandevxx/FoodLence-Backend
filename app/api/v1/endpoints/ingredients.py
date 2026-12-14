"""Knowledge base ingredient search, detail lookup, label parsing, and additive endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ingredient import (
    AdditiveListResponse,
    IngredientDetailResponse,
    IngredientParseRequest,
    IngredientParseResponse,
    IngredientSearchResponse,
)
from app.services import ingredient_service

router = APIRouter(tags=["Knowledge Base"])


@router.get("/ingredients/search", response_model=IngredientSearchResponse)
def search_ingredients(
    q: str = Query(default="", max_length=200, description="Search by name, alias, or E-number"),
    ingredient_type: str | None = Query(
        default=None,
        pattern="^(allergen_source|additive|neutral)$",
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> IngredientSearchResponse:
    """Search the curated knowledge base using exact, alias, E-number, and fuzzy matching."""
    return ingredient_service.search_ingredients(
        db,
        query=q,
        ingredient_type=ingredient_type,
        limit=limit,
        offset=offset,
    )


@router.post("/ingredients/parse", response_model=IngredientParseResponse)
def parse_ingredients(
    payload: IngredientParseRequest,
    db: Session = Depends(get_db),
) -> IngredientParseResponse:
    """Parse a comma-separated label snippet into KB matches without persisting a scan."""
    return ingredient_service.parse_raw_ingredients(db, payload.raw_text)


@router.get("/ingredients/{identifier}", response_model=IngredientDetailResponse)
def get_ingredient_detail(
    identifier: str,
    db: Session = Depends(get_db),
) -> IngredientDetailResponse:
    """Retrieve full ingredient details by slug, canonical name, alias, or E-number."""
    return ingredient_service.get_ingredient_detail(db, identifier)


@router.get("/additives", response_model=AdditiveListResponse)
def list_additives(
    q: str = Query(default="", max_length=120),
    category: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> AdditiveListResponse:
    """Browse and search curated food additives with E-numbers and concern levels."""
    return ingredient_service.list_additives(
        db,
        query=q,
        category_code=category,
        limit=limit,
        offset=offset,
    )
