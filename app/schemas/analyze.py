"""Pydantic v2 schemas for label analysis and safety evaluation."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.schemas.ingredient import IngredientAllergenLink

SafetyVerdict = Literal["safe", "caution", "unsafe"]
OcrEngineType = Literal["mlkit_ondevice", "manual_entry"]
DevicePlatformType = Literal["android", "ios"]


class AnalyzeRequest(BaseModel):
    raw_ocr_text: str = Field(..., min_length=1, max_length=settings.MAX_OCR_TEXT_LENGTH)
    product_name: str | None = Field(default=None, max_length=150)
    profile_id: uuid.UUID | None = None
    ocr_engine: OcrEngineType = "manual_entry"
    ocr_confidence: float | None = Field(default=None, ge=0.0, le=100.0)
    device_platform: DevicePlatformType | None = None

    @field_validator("raw_ocr_text")
    @classmethod
    def clean_ocr_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Ingredient text cannot be blank.")
        return cleaned

    @field_validator("product_name")
    @classmethod
    def clean_product_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SafetyFindingResponse(BaseModel):
    scan_ingredient_id: uuid.UUID
    detected_text: str
    ingredient_id: uuid.UUID
    slug: str
    canonical_name: str
    allergen_code: str | None = None
    allergen_name: str | None = None
    certainty: str | None = None
    source: str | None = None
    severity: str | None = None
    is_precautionary: bool = False
    is_additive_warning: bool = False
    finding: SafetyVerdict
    reason: str


class ScannedIngredientBreakdown(BaseModel):
    scan_ingredient_id: uuid.UUID
    position_index: int
    detected_text: str
    is_precautionary: bool
    matched: bool
    ingredient_id: uuid.UUID | None = None
    slug: str | None = None
    canonical_name: str | None = None
    ingredient_type: str | None = None
    explanation: str | None = None
    e_number: str | None = None
    additive_category: str | None = None
    concern_level: int | None = None
    match_method: str | None = None
    match_score: float | None = None
    allergens: list[IngredientAllergenLink] = Field(default_factory=list)
    status: Literal["safe", "caution", "unsafe", "unmatched"]


class ProfileEvaluationSummary(BaseModel):
    """Viva Bonus: Family Safety Matrix entry for zero-rescan multi-profile evaluation."""

    profile_id: uuid.UUID
    profile_name: str
    is_default: bool
    safety_result: SafetyVerdict
    flagged_allergens: list[str] = Field(default_factory=list)
    findings_count: int = 0


class AnalyzeResponse(BaseModel):
    scan_id: uuid.UUID
    profile_id: uuid.UUID | None = None
    profile_name: str | None = None
    product_name: str | None = None
    raw_ocr_text: str
    safety_result: SafetyVerdict
    is_low_confidence: bool
    model_confidence: float | None = None
    engine_mode: str
    ml_model_version: str | None = None
    processing_ms: int
    scanned_at: datetime
    unmatched_count: int
    unmatched_ingredients: list[str] = Field(default_factory=list)
    findings: list[SafetyFindingResponse] = Field(default_factory=list)
    ingredients: list[ScannedIngredientBreakdown] = Field(default_factory=list)
    family_matrix: list[ProfileEvaluationSummary] = Field(default_factory=list)
