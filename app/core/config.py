"""Application configuration loaded from environment variables."""
from __future__ import annotations

import json
import secrets
from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_FALLBACK_SECRET = "foodlence-dev-only-secret-change-in-production-9f8e7d6c5b4a"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    # Application
    PROJECT_NAME: str = "FoodLence API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Security & JWT
    SECRET_KEY: str = Field(default=_DEV_FALLBACK_SECRET)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # Database (Neon / PostgreSQL)
    DATABASE_URL: str = "postgresql://foodlence_user:foodlence_password@localhost:5432/foodlence_db"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 300

    # CORS
    BACKEND_CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:8000",
            "http://localhost:8080",
            "http://127.0.0.1:8000",
            "http://10.0.2.2:8000",
        ]
    )
    BACKEND_CORS_ORIGIN_REGEX: str | None = r"^http://(localhost|127\.0\.0\.1|10\.0\.2\.2)(:\d+)?$"

    # Analyzer / ML boundary
    ML_ENABLED: bool = True
    ML_MODEL_PATH: str = "ml/models/v0_4_0/ingredient_classifier.joblib"
    FUZZY_MATCH_THRESHOLD: float = Field(default=0.45, ge=0, le=1)
    CONFIDENCE_THRESHOLD: float = Field(default=0.90, ge=0, le=1)

    # Limits & Guardrails
    MAX_OCR_TEXT_LENGTH: int = 10000
    AUTH_RATE_LIMIT_PER_MINUTE: int = 30
    ANALYZE_RATE_LIMIT_PER_MINUTE: int = 60

    # Resend Email Configuration
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "noreply@jillzgems.com"
    PASSWORD_RESET_OTP_EXPIRE_MINUTES: int = 10

    # Google OAuth Configuration (supports both GOOGLE_CLIENT_ID and Client_ID in .env)
    GOOGLE_CLIENT_ID: str = ""
    Client_ID: str = ""

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return []

    @field_validator("ENVIRONMENT")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        name = value.strip().lower()
        return "production" if name == "prod" else name

    @model_validator(mode="after")
    def production_settings(self) -> Settings:
        if self.is_production:
            if self.DEBUG:
                raise ValueError("Set DEBUG=false for production")
            if not self.DATABASE_URL.strip() or self.DATABASE_URL == type(self).model_fields["DATABASE_URL"].default:
                raise ValueError("Provide a production DATABASE_URL")
            if "BACKEND_CORS_ORIGINS" not in self.model_fields_set:
                self.BACKEND_CORS_ORIGINS = []
            if "*" in self.BACKEND_CORS_ORIGINS:
                raise ValueError("Production CORS requires explicit origins")
        return self

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str, info: Any) -> str:
        env = str(info.data.get("ENVIRONMENT", "development")).lower()
        if env == "production" and (
            value.strip() == _DEV_FALLBACK_SECRET or len(value.strip()) < 32
        ):
            raise ValueError(
                "SECRET_KEY must be set to a strong >=32-character secret in production."
            )
        return value or secrets.token_urlsafe(48)

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    @property
    def google_client_ids(self) -> list[str]:
        ids: list[str] = []
        for raw in (self.GOOGLE_CLIENT_ID, self.Client_ID):
            for part in (raw or "").split(","):
                cleaned = part.strip()
                if cleaned and cleaned not in ids:
                    ids.append(cleaned)
        return ids


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
