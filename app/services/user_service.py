"""Authentication, user registration, and rotating refresh-token session service."""
from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ServiceUnavailableError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    refresh_token_expiry,
    verify_password,
)
from app.models.profile import Profile
from app.models.user import PasswordResetToken, RefreshToken, Role, User, UserRole
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    GoogleAuthRequest,
    LoginRequest,
    MessageResponse,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenPairResponse,
    UserResponse,
)
from app.services import email_service

logger = logging.getLogger("foodlence.auth")

_reset_table_initialized = False


def _ensure_password_reset_table(db: Session) -> None:
    """Create app.password_reset_tokens on first use if not yet migrated."""
    global _reset_table_initialized
    if _reset_table_initialized:
        return
    PasswordResetToken.__table__.create(bind=db.get_bind(), checkfirst=True)
    _reset_table_initialized = True


def _hash_reset_otp(user_id: uuid.UUID, otp: str) -> str:
    return hashlib.sha256(f"{user_id}:{otp}".encode("utf-8")).hexdigest()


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


def get_user_by_id(db: Session, user_id: uuid.UUID, session_id: uuid.UUID | None = None) -> User | None:
    stmt = (
        select(User)
        .options(selectinload(User.role_links).selectinload(UserRole.role))
        .where(User.user_id == user_id)
    )
    if session_id is not None:
        stmt = stmt.where(User.refresh_tokens.any(
            (RefreshToken.token_id == session_id) & RefreshToken.revoked_at.is_(None)
        ))
    return db.execute(stmt).scalar_one_or_none()


def _issue_tokens(
    db: Session,
    user: User,
    device_name: str | None = None,
    *,
    admin: bool = False,
) -> TokenPairResponse:
    role = "ADMIN" if admin else "USER"
    # Applies to password, Google, registration and refresh flows.
    if not user.has_only_role(role):
        raise UnauthorizedError(message="Invalid email or password.", code="INVALID_CREDENTIALS")
    # Serialize session creation against an account suspension.
    if not db.scalar(select(User.is_active).where(User.user_id == user.user_id).with_for_update()):
        raise UnauthorizedError("Account unavailable.")
    session_id = uuid.uuid4()
    access_token, expires_in = create_access_token(
        subject=str(user.user_id),
        roles=[role],
        session_id=session_id,
    )
    raw_refresh = generate_refresh_token()
    db.add(
        RefreshToken(
            token_id=session_id,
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


def authenticate_user(db: Session, payload: LoginRequest, *, admin: bool = False) -> AuthResponse:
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

    tokens = _issue_tokens(db, user, device_name=payload.device_name, admin=admin)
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

    # Acquire locks in the same order as suspension, then recheck revocation.
    db.execute(select(User.user_id).where(User.user_id == stored.user_id).with_for_update())
    db.refresh(stored)
    if stored.revoked_at is not None:
        raise UnauthorizedError("Session revoked.")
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


def request_password_reset(db: Session, payload: ForgotPasswordRequest) -> MessageResponse:
    """Generate a 6-digit OTP, persist its hash, and send it via Resend."""
    if settings.is_production and not (settings.RESEND_API_KEY.strip() and settings.EMAIL_FROM.strip()):
        raise ServiceUnavailableError(message="Password reset email is unavailable.")
    _ensure_password_reset_table(db)

    user = db.execute(
        select(User).where(func.lower(User.email) == payload.email.lower())
    ).scalar_one_or_none()

    generic_msg = (
        "If an account with that email exists, a 6-digit verification code has been sent."
    )

    if user is None or not user.is_active or not user.has_only_role("USER"):
        return MessageResponse(message=generic_msg)

    now = datetime.now(timezone.utc)
    # Invalidate any previously issued unused codes for this user
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.user_id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )

    otp = f"{secrets.randbelow(1_000_000):06d}"
    expire_minutes = max(1, settings.PASSWORD_RESET_OTP_EXPIRE_MINUTES)
    db.add(
        PasswordResetToken(
            user_id=user.user_id,
            code_hash=_hash_reset_otp(user.user_id, otp),
            expires_at=now + timedelta(minutes=expire_minutes),
        )
    )
    db.flush()

    # Dispatch email before committing so failed delivery rolls back cleanly
    email_service.send_password_reset_otp(
        to_email=user.email,
        display_name=user.display_name,
        otp=otp,
        expire_minutes=expire_minutes,
    )
    db.commit()
    return MessageResponse(message=generic_msg)


def reset_password(db: Session, payload: ResetPasswordRequest) -> MessageResponse:
    """Verify the 6-digit OTP, update the user's password, and revoke active sessions."""
    _ensure_password_reset_table(db)

    user = db.execute(
        select(User).where(func.lower(User.email) == payload.email.lower())
    ).scalar_one_or_none()

    if user is None or not user.is_active or not user.has_only_role("USER"):
        raise BadRequestError(
            message="Invalid or expired verification code.",
            code="INVALID_RESET_CODE",
        )

    now = datetime.now(timezone.utc)
    expected_hash = _hash_reset_otp(user.user_id, payload.otp)

    token = db.execute(
        select(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.user_id,
            PasswordResetToken.code_hash == expected_hash,
            PasswordResetToken.used_at.is_(None),
        )
        .order_by(PasswordResetToken.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if token is None or token.expires_at <= now:
        raise BadRequestError(
            message="Invalid or expired verification code.",
            code="INVALID_RESET_CODE",
        )

    user.password_hash = hash_password(payload.new_password)
    user.updated_at = now
    token.used_at = now

    # Revoke all existing refresh tokens so compromised sessions cannot continue
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()

    return MessageResponse(
        message="Password reset successfully. Please sign in with your new password."
    )


def _verify_google_credentials(
    *,
    id_token: str | None,
    access_token: str | None,
) -> tuple[str, str]:
    """Verify Google OAuth id_token or access_token with Google and return (email, name)."""
    allowed_client_ids = set(settings.google_client_ids)

    try:
        if id_token and id_token.strip():
            resp = httpx.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": id_token.strip()},
                timeout=15.0,
            )
            if resp.status_code != 200:
                logger.warning("Google id_token verification failed: status=%s", resp.status_code)
                raise UnauthorizedError(
                    message="Google sign-in token is invalid or expired.",
                    code="INVALID_GOOGLE_TOKEN",
                )
            data = resp.json()
            aud = str(data.get("aud") or "").strip()
            azp = str(data.get("azp") or "").strip()
            if allowed_client_ids and aud not in allowed_client_ids and azp not in allowed_client_ids:
                logger.warning(
                    "Google id_token audience mismatch: aud=%s azp=%s",
                    aud,
                    azp,
                )
                raise UnauthorizedError(
                    message="Google sign-in token does not match this application.",
                    code="GOOGLE_CLIENT_MISMATCH",
                )
            email = str(data.get("email") or "").strip().lower()
            email_verified = str(data.get("email_verified") or "").lower() == "true"
            name = str(data.get("name") or "").strip()
        else:
            assert access_token is not None
            resp = httpx.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token.strip()}"},
                timeout=15.0,
            )
            if resp.status_code != 200:
                logger.warning("Google userinfo lookup failed: status=%s", resp.status_code)
                raise UnauthorizedError(
                    message="Google sign-in token is invalid or expired.",
                    code="INVALID_GOOGLE_TOKEN",
                )
            data = resp.json()
            email = str(data.get("email") or "").strip().lower()
            email_verified = bool(data.get("email_verified", True))
            name = str(data.get("name") or "").strip()
    except UnauthorizedError:
        raise
    except Exception as exc:
        logger.exception("Failed to contact Google OAuth verification endpoint: %s", exc)
        raise ServiceUnavailableError(
            message="Could not verify Google account right now. Please try again.",
            code="GOOGLE_AUTH_UNAVAILABLE",
        ) from exc

    if not email or not email_verified:
        raise UnauthorizedError(
            message="Your Google account must have a verified email address.",
            code="GOOGLE_EMAIL_UNVERIFIED",
        )

    display_name = name or email.split("@")[0]
    return email, display_name[:150]


def authenticate_with_google(db: Session, payload: GoogleAuthRequest) -> AuthResponse:
    """Sign in or auto-register a user using verified Google OAuth credentials."""
    email, display_name = _verify_google_credentials(
        id_token=payload.id_token,
        access_token=payload.access_token,
    )

    stmt = (
        select(User)
        .options(selectinload(User.role_links).selectinload(UserRole.role))
        .where(func.lower(User.email) == email.lower())
    )
    user = db.execute(stmt).scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if user is not None:
        if not user.is_active:
            raise UnauthorizedError(
                message="This account has been deactivated.",
                code="ACCOUNT_INACTIVE",
            )
        if user.email_verified_at is None:
            user.email_verified_at = now
        tokens = _issue_tokens(db, user, device_name=payload.device_name)
        db.commit()
        return AuthResponse(user=serialize_user(user), tokens=tokens)

    # First-time Google user: provision account, default USER role, and default profile
    user = User(
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        display_name=display_name,
        disclaimer_accepted_at=now,
        email_verified_at=now,
        is_active=True,
    )
    db.add(user)
    db.flush()

    user_role = db.execute(select(Role).where(Role.code == "USER")).scalar_one_or_none()
    if user_role is not None:
        db.add(UserRole(user_id=user.user_id, role_id=user_role.role_id))

    db.add(
        Profile(
            user_id=user.user_id,
            profile_name=display_name[:100],
            is_default=True,
        )
    )
    db.flush()

    loaded_user = get_user_by_id(db, user.user_id)
    assert loaded_user is not None
    tokens = _issue_tokens(db, loaded_user, device_name=payload.device_name)
    db.commit()
    db.refresh(loaded_user)
    return AuthResponse(user=serialize_user(loaded_user), tokens=tokens)
