"""Structured application exceptions and FastAPI global error handlers."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.config import settings

logger = logging.getLogger("foodlence.errors")


class AppError(Exception):
    """Base domain exception mapped to a consistent HTTP JSON error envelope."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "BAD_REQUEST",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


class BadRequestError(AppError):
    """Raised when client input or query parameters fail validation."""

    def __init__(self, message: str, code: str = "BAD_REQUEST", details: Any = None) -> None:
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST, code=code, details=details)


class UnauthorizedError(AppError):
    """Raised when authentication credentials are missing, invalid, or expired."""

    def __init__(self, message: str = "Authentication required.", code: str = "UNAUTHORIZED") -> None:
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED, code=code)


class ForbiddenError(AppError):
    """Raised when an authenticated user lacks permission for a resource."""

    def __init__(self, message: str = "Permission denied.", code: str = "FORBIDDEN") -> None:
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN, code=code)


class NotFoundError(AppError):
    """Raised when a requested resource does not exist or is not owned by the user."""

    def __init__(self, message: str = "Resource not found.", code: str = "NOT_FOUND") -> None:
        super().__init__(message, status_code=status.HTTP_404_NOT_FOUND, code=code)


class ConflictError(AppError):
    """Raised when a state change conflicts with an existing record or limit."""

    def __init__(self, message: str, code: str = "CONFLICT", details: Any = None) -> None:
        super().__init__(message, status_code=status.HTTP_409_CONFLICT, code=code, details=details)


class RateLimitError(AppError):
    """Raised when a client exceeds the sliding-window rate limit."""

    def __init__(
        self,
        message: str = "Too many requests. Please slow down and try again shortly.",
        retry_after: int = 60,
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="RATE_LIMIT_EXCEEDED",
            details={"retry_after_seconds": retry_after},
        )
        self.retry_after = retry_after


class ServiceUnavailableError(AppError):
    """Raised when an upstream dependency or service is temporarily unavailable."""

    def __init__(
        self,
        message: str = "Service temporarily unavailable.",
        code: str = "SERVICE_UNAVAILABLE",
    ) -> None:
        super().__init__(message, status_code=status.HTTP_503_SERVICE_UNAVAILABLE, code=code)


def _error_payload(request: Request, code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": getattr(request.state, "request_id", None),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global structured exception handlers to the FastAPI instance."""

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        headers: dict[str, str] = {}
        if isinstance(exc, RateLimitError):
            headers["Retry-After"] = str(exc.retry_after)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, exc.code, exc.message, exc.details),
            headers=headers,
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        details = None if isinstance(exc.detail, str) else exc.detail
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, f"HTTP_{exc.status_code}", message, details),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        cleaned = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", []) if loc != "body"),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                request,
                "VALIDATION_ERROR",
                "One or more input fields are invalid.",
                cleaned,
            ),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        raw = str(getattr(exc, "orig", exc))
        lowered = raw.lower()
        if "at most 5 profiles" in lowered:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=_error_payload(
                    request,
                    "PROFILE_LIMIT_REACHED",
                    "A user may have at most 5 allergen profiles.",
                ),
            )
        if "uq_profile_name_per_user" in lowered:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=_error_payload(
                    request,
                    "DUPLICATE_PROFILE_NAME",
                    "You already have a profile with this name.",
                ),
            )
        if "users_email_key" in lowered or "email" in lowered and "unique" in lowered:
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=_error_payload(
                    request,
                    "EMAIL_ALREADY_REGISTERED",
                    "An account with this email already exists.",
                ),
            )
        logger.warning("Database integrity error: %s", raw)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_payload(
                request,
                "CONFLICT",
                "The requested change conflicts with existing data.",
                raw if settings.DEBUG and not settings.is_production else None,
            ),
        )

    @app.exception_handler(OperationalError)
    async def db_operational_handler(request: Request, exc: OperationalError) -> JSONResponse:
        logger.error("Database operational error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_error_payload(
                request,
                "DATABASE_UNAVAILABLE",
                "Database connection is temporarily unavailable. Please retry shortly.",
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                request,
                "INTERNAL_SERVER_ERROR",
                "An unexpected server error occurred.",
                str(exc) if settings.DEBUG and not settings.is_production else None,
            ),
        )
