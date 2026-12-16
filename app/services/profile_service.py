"""Profile CRUD, allergen catalog, and avoided-additive management with tenant isolation."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.additive import AdditiveDetail
from app.models.allergen import AllergenGroup
from app.models.ingredient import Ingredient
from app.models.profile import Profile, ProfileAdditive, ProfileAllergen
from app.schemas.profile import (
    AllergenGroupResponse,
    ProfileAdditiveResponse,
    ProfileAllergenInput,
    ProfileAllergenResponse,
    ProfileCreateRequest,
    ProfileListResponse,
    ProfileResponse,
    ProfileUpdateRequest,
)

MAX_PROFILES_PER_USER = 5


def list_allergen_groups(db: Session) -> list[AllergenGroupResponse]:
    """Return all active canonical allergen groups ordered for display."""
    rows = db.execute(
        select(AllergenGroup)
        .where(AllergenGroup.is_active.is_(True))
        .order_by(AllergenGroup.display_order.asc(), AllergenGroup.name.asc())
    ).scalars().all()
    return [AllergenGroupResponse.model_validate(row) for row in rows]


def get_allergen_group_by_code(db: Session, allergen_code: str) -> AllergenGroupResponse:
    """Fetch a single active allergen group by its canonical code."""
    normalized = allergen_code.strip().upper().replace("-", "_")
    row = db.execute(
        select(AllergenGroup).where(
            AllergenGroup.code == normalized,
            AllergenGroup.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(
            message=f"Allergen group '{allergen_code}' not found.",
            code="ALLERGEN_NOT_FOUND",
        )
    return AllergenGroupResponse.model_validate(row)


def _profile_query():
    return select(Profile).options(
        selectinload(Profile.allergens).selectinload(ProfileAllergen.allergen_group),
        selectinload(Profile.additives)
        .selectinload(ProfileAdditive.ingredient)
        .selectinload(Ingredient.additive_detail)
        .selectinload(AdditiveDetail.category),
    )


def serialize_profile(profile: Profile) -> ProfileResponse:
    allergens = sorted(
        [
            ProfileAllergenResponse(
                allergen_group_id=link.allergen_group_id,
                code=link.allergen_group.code,
                name=link.allergen_group.name,
                icon_code=link.allergen_group.icon_code,
                severity=link.severity,
            )
            for link in profile.allergens
            if link.allergen_group is not None
        ],
        key=lambda a: a.allergen_group_id,
    )

    additives = []
    for link in profile.additives:
        ing = link.ingredient
        if ing is None:
            continue
        detail = ing.additive_detail
        additives.append(
            ProfileAdditiveResponse(
                ingredient_id=ing.ingredient_id,
                slug=ing.slug,
                canonical_name=ing.canonical_name,
                e_number=detail.e_number if detail else None,
                category=detail.category.name if detail and detail.category else None,
                concern_level=detail.concern_level if detail else None,
            )
        )
    additives.sort(key=lambda a: a.canonical_name.lower())

    return ProfileResponse(
        profile_id=profile.profile_id,
        profile_name=profile.profile_name,
        is_default=profile.is_default,
        allergens=allergens,
        avoided_additives=additives,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def list_profiles(db: Session, user_id: uuid.UUID) -> ProfileListResponse:
    profiles = db.execute(
        _profile_query()
        .where(Profile.user_id == user_id)
        .order_by(Profile.is_default.desc(), Profile.created_at.asc())
    ).scalars().all()
    return ProfileListResponse(
        items=[serialize_profile(p) for p in profiles],
        total=len(profiles),
        max_profiles=MAX_PROFILES_PER_USER,
    )


def get_profile_entity(db: Session, user_id: uuid.UUID, profile_id: uuid.UUID) -> Profile:
    profile = db.execute(
        _profile_query().where(
            Profile.profile_id == profile_id,
            Profile.user_id == user_id,
        )
    ).scalar_one_or_none()
    if profile is None:
        raise NotFoundError(
            message="Allergen profile not found.",
            code="PROFILE_NOT_FOUND",
        )
    return profile


def get_default_profile_entity(db: Session, user_id: uuid.UUID) -> Profile | None:
    return db.execute(
        _profile_query()
        .where(Profile.user_id == user_id)
        .order_by(Profile.is_default.desc(), Profile.created_at.asc())
        .limit(1)
    ).scalar_one_or_none()


def _resolve_allergen_inputs(
    db: Session,
    items: list[ProfileAllergenInput],
) -> list[tuple[int, str]]:
    if not items:
        return []
    codes = {item.allergen_code for item in items}
    groups = db.execute(
        select(AllergenGroup).where(
            AllergenGroup.code.in_(codes),
            AllergenGroup.is_active.is_(True),
        )
    ).scalars().all()
    code_to_id = {g.code: g.allergen_group_id for g in groups}
    unknown = sorted(codes - set(code_to_id.keys()))
    if unknown:
        raise BadRequestError(
            message=f"Unknown allergen code(s): {', '.join(unknown)}.",
            code="INVALID_ALLERGEN_CODE",
            details={"unknown_codes": unknown},
        )
    deduped: dict[int, str] = {}
    for item in items:
        deduped[code_to_id[item.allergen_code]] = item.severity
    return list(deduped.items())


def _resolve_additive_slugs(db: Session, slugs: list[str]) -> list[uuid.UUID]:
    cleaned = list(dict.fromkeys(s.strip().lower() for s in slugs if s and s.strip()))
    if not cleaned:
        return []
    rows = db.execute(
        select(Ingredient).where(
            Ingredient.slug.in_(cleaned),
            Ingredient.ingredient_type == "additive",
            Ingredient.is_active.is_(True),
        )
    ).scalars().all()
    slug_to_id = {r.slug: r.ingredient_id for r in rows}
    unknown = sorted(set(cleaned) - set(slug_to_id.keys()))
    if unknown:
        raise BadRequestError(
            message=f"Unknown additive slug(s): {', '.join(unknown)}.",
            code="INVALID_ADDITIVE_SLUG",
            details={"unknown_slugs": unknown},
        )
    return [slug_to_id[s] for s in cleaned]


def create_profile(
    db: Session,
    user_id: uuid.UUID,
    payload: ProfileCreateRequest,
) -> ProfileResponse:
    current_count = db.execute(
        select(func.count()).select_from(Profile).where(Profile.user_id == user_id)
    ).scalar_one()
    if current_count >= MAX_PROFILES_PER_USER:
        raise ConflictError(
            message="A user may have at most 5 allergen profiles.",
            code="PROFILE_LIMIT_REACHED",
        )

    dup = db.execute(
        select(Profile.profile_id).where(
            Profile.user_id == user_id,
            func.lower(Profile.profile_name) == payload.profile_name.lower(),
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise ConflictError(
            message="You already have a profile with this name.",
            code="DUPLICATE_PROFILE_NAME",
        )

    allergen_pairs = _resolve_allergen_inputs(db, payload.allergens)
    additive_ids = _resolve_additive_slugs(db, payload.avoided_additive_slugs)

    make_default = payload.is_default or current_count == 0
    profile = Profile(
        user_id=user_id,
        profile_name=payload.profile_name,
        is_default=make_default,
    )
    db.add(profile)
    db.flush()

    for group_id, severity in allergen_pairs:
        db.add(
            ProfileAllergen(
                profile_id=profile.profile_id,
                allergen_group_id=group_id,
                severity=severity,
            )
        )
    for ingredient_id in additive_ids:
        db.add(
            ProfileAdditive(
                profile_id=profile.profile_id,
                ingredient_id=ingredient_id,
            )
        )

    db.commit()
    refreshed = get_profile_entity(db, user_id, profile.profile_id)
    return serialize_profile(refreshed)


def update_profile(
    db: Session,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    payload: ProfileUpdateRequest,
) -> ProfileResponse:
    profile = get_profile_entity(db, user_id, profile_id)

    if payload.profile_name is not None and payload.profile_name.lower() != profile.profile_name.lower():
        dup = db.execute(
            select(Profile.profile_id).where(
                Profile.user_id == user_id,
                Profile.profile_id != profile_id,
                func.lower(Profile.profile_name) == payload.profile_name.lower(),
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise ConflictError(
                message="You already have a profile with this name.",
                code="DUPLICATE_PROFILE_NAME",
            )
        profile.profile_name = payload.profile_name

    if payload.is_default is True:
        profile.is_default = True

    if payload.allergens is not None:
        allergen_pairs = _resolve_allergen_inputs(db, payload.allergens)
        profile.allergens.clear()
        db.flush()
        for group_id, severity in allergen_pairs:
            profile.allergens.append(
                ProfileAllergen(
                    profile_id=profile.profile_id,
                    allergen_group_id=group_id,
                    severity=severity,
                )
            )

    if payload.avoided_additive_slugs is not None:
        additive_ids = _resolve_additive_slugs(db, payload.avoided_additive_slugs)
        profile.additives.clear()
        db.flush()
        for ingredient_id in additive_ids:
            profile.additives.append(
                ProfileAdditive(
                    profile_id=profile.profile_id,
                    ingredient_id=ingredient_id,
                )
            )

    db.commit()
    refreshed = get_profile_entity(db, user_id, profile_id)
    return serialize_profile(refreshed)


def set_default_profile(
    db: Session,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
) -> ProfileResponse:
    profile = get_profile_entity(db, user_id, profile_id)
    profile.is_default = True
    db.commit()
    refreshed = get_profile_entity(db, user_id, profile_id)
    return serialize_profile(refreshed)


def delete_profile(db: Session, user_id: uuid.UUID, profile_id: uuid.UUID) -> None:
    profile = get_profile_entity(db, user_id, profile_id)
    was_default = profile.is_default
    db.delete(profile)
    db.flush()

    if was_default:
        next_profile = db.execute(
            select(Profile)
            .where(Profile.user_id == user_id)
            .order_by(Profile.created_at.asc())
            .limit(1)
        ).scalar_one_or_none()
        if next_profile is not None:
            next_profile.is_default = True

    db.commit()
