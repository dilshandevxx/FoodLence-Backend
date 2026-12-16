"""Allergen catalog and multi-profile CRUD endpoints (/api/v1/allergens, /api/v1/profiles)."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.profile import (
    AllergenGroupResponse,
    ProfileCreateRequest,
    ProfileListResponse,
    ProfileResponse,
    ProfileUpdateRequest,
)
from app.services import profile_service

router = APIRouter(tags=["Profiles & Allergens"])


@router.get("/allergens", response_model=list[AllergenGroupResponse])
def list_allergens(db: Session = Depends(get_db)) -> list[AllergenGroupResponse]:
    """Return the canonical allergen groups from kb.allergen_groups (9 major + sulfites)."""
    return profile_service.list_allergen_groups(db)


@router.get("/allergens/{allergen_code}", response_model=AllergenGroupResponse)
def get_allergen_by_code(
    allergen_code: str,
    db: Session = Depends(get_db),
) -> AllergenGroupResponse:
    """Return metadata for a single active allergen group by code."""
    return profile_service.get_allergen_group_by_code(db, allergen_code)


@router.get("/profiles", response_model=ProfileListResponse)
def list_user_profiles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileListResponse:
    """List all allergen profiles belonging to the authenticated user (max 5)."""
    return profile_service.list_profiles(db, current_user.user_id)


@router.post(
    "/profiles",
    response_model=ProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user_profile(
    payload: ProfileCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Create a new allergen profile (max 5 per user)."""
    return profile_service.create_profile(db, current_user.user_id, payload)


@router.get("/profiles/{profile_id}", response_model=ProfileResponse)
def get_user_profile(
    profile_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Fetch a single profile owned by the authenticated user."""
    profile = profile_service.get_profile_entity(db, current_user.user_id, profile_id)
    return profile_service.serialize_profile(profile)


@router.patch("/profiles/{profile_id}", response_model=ProfileResponse)
def update_user_profile(
    profile_id: uuid.UUID,
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Update profile name, default status, allergens, or avoided additives."""
    return profile_service.update_profile(db, current_user.user_id, profile_id, payload)


@router.post("/profiles/{profile_id}/default", response_model=ProfileResponse)
def make_default_profile(
    profile_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Set the specified owned profile as the user's active/default profile."""
    return profile_service.set_default_profile(db, current_user.user_id, profile_id)


@router.delete("/profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user_profile(
    profile_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete an owned profile; auto-promotes another profile if the deleted one was default."""
    profile_service.delete_profile(db, current_user.user_id, profile_id)
