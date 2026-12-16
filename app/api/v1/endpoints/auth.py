"""Authentication & session endpoints (/api/v1/auth)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_authenticated_account, get_current_user, rate_limit_auth
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    GoogleAuthRequest,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
)
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Register a new user account, record medical disclaimer, and create a default profile."""
    return user_service.register_user(db, payload)


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Authenticate with email/password and issue access + rotating refresh tokens."""
    return user_service.authenticate_user(db, payload)


@router.post("/admin/login", response_model=AuthResponse, dependencies=[Depends(rate_limit_auth)])
def admin_login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Sign in a dedicated dashboard account."""
    return user_service.authenticate_user(db, payload, admin=True)


@router.post(
    "/refresh",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def refresh_tokens(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Rotate refresh token and return a new token pair."""
    return user_service.rotate_refresh_token(db, payload)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest,
    current_user: User = Depends(get_authenticated_account),
    db: Session = Depends(get_db),
) -> None:
    """Revoke the current device's refresh token."""
    user_service.revoke_refresh_token(db, payload.refresh_token, current_user.user_id)


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user's profile and roles."""
    return user_service.serialize_user(current_user)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Send a 6-digit password reset verification code to the user's email via Resend."""
    return user_service.request_password_reset(db, payload)


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Verify the 6-digit OTP and set a new password."""
    return user_service.reset_password(db, payload)


@router.post(
    "/google",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def google_login(
    payload: GoogleAuthRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Authenticate or auto-register a user via Google OAuth id_token/access_token."""
    return user_service.authenticate_with_google(db, payload)
