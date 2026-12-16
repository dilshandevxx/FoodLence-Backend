"""Pydantic v2 schemas for scan history and personal safety analytics."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.analyze import (
    ProfileEvaluationSummary,
    SafetyFindingResponse,
    SafetyVerdict,
    ScannedIngredientBreakdown,
)


class ScanHistoryItem(BaseModel):
    """Summary schema for a single food label scan history record."""

    scan_id: uuid.UUID
    profile_id: uuid.UUID | None = None
    profile_name: str | None = None
    product_name: str | None = None
    raw_ocr_text_preview: str
    safety_result: SafetyVerdict
    is_low_confidence: bool
    ocr_engine: str
    processing_ms: int | None = None
    ingredient_count: int = 0
    flagged_count: int = 0
    unmatched_count: int = 0
    scanned_at: datetime


class ScanHistoryListResponse(BaseModel):
    """Paginated response wrapper for user scan history listings."""

    items: list[ScanHistoryItem]
    total: int
    limit: int
    offset: int


class ScanDetailResponse(BaseModel):
    """Detailed scan audit response including breakdowns, findings, and family matrix."""

    scan_id: uuid.UUID
    profile_id: uuid.UUID | None = None
    profile_name: str | None = None
    product_name: str | None = None
    raw_ocr_text: str
    safety_result: SafetyVerdict
    is_low_confidence: bool
    model_confidence: float | None = None
    ml_model_version: str | None = None
    ocr_engine: str
    processing_ms: int | None = None
    scanned_at: datetime
    unmatched_count: int
    unmatched_ingredients: list[str] = Field(default_factory=list)
    findings: list[SafetyFindingResponse] = Field(default_factory=list)
    ingredients: list[ScannedIngredientBreakdown] = Field(default_factory=list)
    family_matrix: list[ProfileEvaluationSummary] = Field(default_factory=list)


class ReEvaluateResponse(BaseModel):
    """Result of re-evaluating an existing scan against a different owned profile."""

    scan_id: uuid.UUID
    profile_id: uuid.UUID
    profile_name: str
    safety_result: SafetyVerdict
    unmatched_count: int
    findings: list[SafetyFindingResponse] = Field(default_factory=list)


class TopAllergenStat(BaseModel):
    code: str
    name: str
    count: int


class HistoryStatsResponse(BaseModel):
    """Aggregated scan verdict counts and top triggered allergens for a user."""

    total_scans: int
    safe_count: int
    caution_count: int
    unsafe_count: int
    top_triggered_allergens: list[TopAllergenStat] = Field(default_factory=list)
