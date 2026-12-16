"""Pydantic v2 schemas for knowledge base ingredients and additives."""
from __future__ import annotations

import uuid

from pydantic import BaseModel, Field, field_validator


class IngredientAllergenLink(BaseModel):
    code: str
    name: str
    certainty: str  # 'definite' | 'probable' | 'possible'
    source: str  # 'FDA' | 'EFSA' | 'CODEX' | 'MANUFACTURER' | 'TEAM_REVIEW'
    note: str | None = None


class IngredientSummaryResponse(BaseModel):
    ingredient_id: uuid.UUID
    slug: str
    canonical_name: str
    ingredient_type: str  # 'allergen_source' | 'additive' | 'neutral'
    explanation: str | None = None
    e_number: str | None = None
    additive_category: str | None = None
    concern_level: int | None = None
    allergens: list[IngredientAllergenLink] = Field(default_factory=list)
    match_method: str | None = None
    match_score: float | None = None


class IngredientDetailResponse(IngredientSummaryResponse):
    aliases: list[str] = Field(default_factory=list)


class IngredientSearchResponse(BaseModel):
    query: str
    items: list[IngredientSummaryResponse]
    total: int


class IngredientParseRequest(BaseModel):
    """Request schema for stateless ingredient label parsing."""

    raw_text: str = Field(..., min_length=1, max_length=10000)

    @field_validator("raw_text")
    @classmethod
    def clean_raw_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Ingredient text cannot be blank.")
        return cleaned


class ParsedIngredientItem(BaseModel):
    detected_text: str
    is_precautionary: bool
    matched: bool
    ingredient: IngredientSummaryResponse | None = None


class IngredientParseResponse(BaseModel):
    items: list[ParsedIngredientItem]
    matched_count: int
    unmatched_count: int


class AdditiveListResponse(BaseModel):
    items: list[IngredientSummaryResponse]
    total: int
    limit: int
    offset: int
