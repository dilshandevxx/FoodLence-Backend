"""Pydantic v2 schemas for allergen catalog, profiles, and avoided additives."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SeverityLevel = Literal["mild", "moderate", "severe"]


class AllergenGroupResponse(BaseModel):
    """Canonical allergen group metadata from the knowledge base."""

    model_config = ConfigDict(from_attributes=True)

    allergen_group_id: int
    code: str
    name: str
    description: str | None = None
    is_major: bool
    icon_code: str
    display_order: int


class ProfileAllergenInput(BaseModel):
    allergen_code: str = Field(..., min_length=2, max_length=30)
    severity: SeverityLevel = "moderate"

    @field_validator("allergen_code")
    @classmethod
    def uppercase_code(cls, value: str) -> str:
        return value.strip().upper().replace("-", "_")


class ProfileAllergenResponse(BaseModel):
    allergen_group_id: int
    code: str
    name: str
    icon_code: str
    severity: SeverityLevel


class ProfileAdditiveResponse(BaseModel):
    ingredient_id: uuid.UUID
    slug: str
    canonical_name: str
    e_number: str | None = None
    category: str | None = None
    concern_level: int | None = None


class ProfileCreateRequest(BaseModel):
    """Request schema for creating a dietary allergen profile."""

    profile_name: str = Field(..., min_length=1, max_length=100)
    is_default: bool = False
    allergens: list[ProfileAllergenInput] = Field(default_factory=list)
    avoided_additive_slugs: list[str] = Field(default_factory=list)

    @field_validator("profile_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Profile name cannot be blank.")
        return cleaned


class ProfileUpdateRequest(BaseModel):
    """Request schema for partially updating an existing allergen profile."""

    profile_name: str | None = Field(default=None, min_length=1, max_length=100)
    is_default: bool | None = None
    allergens: list[ProfileAllergenInput] | None = None
    avoided_additive_slugs: list[str] | None = None

    @field_validator("profile_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Profile name cannot be blank.")
        return cleaned


class ProfileResponse(BaseModel):
    """Serialized dietary profile with monitored allergens and avoided additives."""

    profile_id: uuid.UUID
    profile_name: str
    is_default: bool
    allergens: list[ProfileAllergenResponse] = Field(default_factory=list)
    avoided_additives: list[ProfileAdditiveResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProfileListResponse(BaseModel):
    """Paginated/bounded list of a user's dietary profiles and account cap."""

    items: list[ProfileResponse]
    total: int
    max_profiles: int = 5
