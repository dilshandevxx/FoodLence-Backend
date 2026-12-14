"""Authentication, user registration, and rotating refresh-token session service."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    refresh_token_expiry,
    verify_password,
)
from app.models.profile import Profile
from app.models.user import RefreshToken, Role, User, UserRole
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenPairResponse,
    UserResponse,
)


def serialize_user(user: User) -> UserResponse:
    roles = [link.role.code for link in user.role_links if link.role] or ["USER"]
    return UserResponse(
        user_id=user.user_id,
        email=user.email,
        display_name=user.display_name,
        roles=roles,
        disclaimer_accepted_at=user.disclaimer_accepted_at,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def get_user_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    stmt = (
        select(User)
        .options(selectinload(User.role_links).selectinload(UserRole.role))
        .where(User.user_id == user_id)
    )
    return db.execute(stmt).scalar_one_or_none()


def _issue_tokens(
    db: Session,
    user: User,
    device_name: str | None = None,
) -> TokenPairResponse:
    roles = [link.role.code for link in user.role_links if link.role] or ["USER"]
    access_token, expires_in = create_access_token(
        subject=str(user.user_id),
        roles=roles,
    )
    raw_refresh = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.user_id,
            token_hash=hash_refresh_token(raw_refresh),
            device_name=device_name,
            expires_at=refresh_token_expiry(),
        )
    )
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
        expires_in=expires_in,
    )


def register_user(db: Session, payload: RegisterRequest) -> AuthResponse:
    existing = db.execute(
        select(User.user_id).where(func.lower(User.email) == payload.email.lower())
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            message="An account with this email already exists.",
            code="EMAIL_ALREADY_REGISTERED",
        )

    now = datetime.now(timezone.utc)
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        disclaimer_accepted_at=now,
        is_active=True,
    )
    db.add(user)
    db.flush()

    # Assign default USER role if present in app.roles
    user_role = db.execute(select(Role).where(Role.code == "USER")).scalar_one_or_none()
    if user_role is not None:
        db.add(UserRole(user_id=user.user_id, role_id=user_role.role_id))

    # Automatically provision the user's primary default allergen profile
    first_profile_name = payload.display_name[:100]
    db.add(
        Profile(
            user_id=user.user_id,
            profile_name=first_profile_name,
            is_default=True,
        )
    )
    db.flush()

    # Reload role links before minting JWT
    loaded_user = get_user_by_id(db, user.user_id)
    assert loaded_user is not None
    tokens = _issue_tokens(db, loaded_user, device_name=payload.device_name)
    db.commit()
    db.refresh(loaded_user)

    return AuthResponse(user=serialize_user(loaded_user), tokens=tokens)


def authenticate_user(db: Session, payload: LoginRequest) -> AuthResponse:
    stmt = (
        select(User)
        .options(selectinload(User.role_links).selectinload(UserRole.role))
        .where(func.lower(User.email) == payload.email.lower())
    )
    user = db.execute(stmt).scalar_one_or_none()

    # Always return generic 401 to prevent user/email enumeration
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError(
            message="Invalid email or password.",
            code="INVALID_CREDENTIALS",
        )
    if not user.is_active:
        raise UnauthorizedError(
            message="This account has been deactivated.",
            code="ACCOUNT_INACTIVE",
        )

    tokens = _issue_tokens(db, user, device_name=payload.device_name)
    db.commit()
    return AuthResponse(user=serialize_user(user), tokens=tokens)


def rotate_refresh_token(db: Session, payload: RefreshTokenRequest) -> AuthResponse:
    token_hash = hash_refresh_token(payload.refresh_token)
    stored = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()

    if stored is None:
        raise UnauthorizedError(
            message="Refresh token is invalid.",
            code="INVALID_REFRESH_TOKEN",
        )

    now = datetime.now(timezone.utc)

    # Reuse detection: if a previously revoked token is presented again, revoke all user sessions
    if stored.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == stored.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        raise UnauthorizedError(
            message="Refresh token has already been revoked. Please sign in again.",
            code="REFRESH_TOKEN_REUSED",
        )

    if stored.expires_at <= now:
        stored.revoked_at = now
        db.commit()
        raise UnauthorizedError(
            message="Refresh token has expired. Please sign in again.",
            code="REFRESH_TOKEN_EXPIRED",
        )

    user = get_user_by_id(db, stored.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError(
            message="User account is unavailable.",
            code="ACCOUNT_INACTIVE",
        )

    stored.revoked_at = now
    tokens = _issue_tokens(
        db,
        user,
        device_name=payload.device_name or stored.device_name,
    )
    db.commit()
    return AuthResponse(user=serialize_user(user), tokens=tokens)


def revoke_refresh_token(db: Session, refresh_token: str, user_id: uuid.UUID) -> None:
    token_hash = hash_refresh_token(refresh_token)
    stored = db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.user_id == user_id,
        )
    ).scalar_one_or_none()
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = datetime.now(timezone.utc)
        db.commit()
