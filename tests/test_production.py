"""Production startup and readiness checks without external services."""
import asyncio
import logging

import pytest
from pydantic import ValidationError

from app import main
from app.core.config import Settings, settings
from app.core.exceptions import ServiceUnavailableError
from app.nlp import model_loader
from app.services import email_service


def production(**overrides):
    values = {
        "ENVIRONMENT": "production", "DEBUG": False, "SECRET_KEY": "x" * 48,
        "DATABASE_URL": "postgresql://localhost/test_only", "BACKEND_CORS_ORIGINS": [],
    }
    return Settings(_env_file=None, **{**values, **overrides})


@pytest.mark.parametrize("invalid", [
    {"DEBUG": True}, {"SECRET_KEY": "short"}, {"DATABASE_URL": ""},
    {"BACKEND_CORS_ORIGINS": ["*"]}, {"CONFIDENCE_THRESHOLD": 1.1},
])
def test_reject_invalid_production_settings(invalid):
    with pytest.raises(ValidationError):
        production(**invalid)


def test_production_requires_explicit_signing_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="production", DEBUG=False, DATABASE_URL="postgresql://localhost/test")


def test_missing_sender_cannot_send_mail(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "RESEND_API_KEY", "fixture")
    monkeypatch.setattr(settings, "EMAIL_FROM", "")
    monkeypatch.setattr(email_service.httpx, "post", lambda *a, **kw: pytest.fail("Unexpected delivery"))
    with pytest.raises(ServiceUnavailableError):
        email_service.send_password_reset_otp(to_email="test@example.org", display_name="Test", otp="000000")


@pytest.mark.parametrize("enabled", [True, False])
def test_production_warmup(monkeypatch, enabled):
    monkeypatch.setattr(main, "settings", production(ML_ENABLED=enabled))
    calls = []
    monkeypatch.setattr(model_loader, "warm_up", lambda: calls.append("warm"))
    monkeypatch.setattr(model_loader, "get_model_metadata", lambda: {"version": "test"})
    app = main.FastAPI()

    async def start():
        async with main.lifespan(app):
            assert app.state.model_version == ("test" if enabled else None)

    asyncio.run(start())
    assert calls == (["warm"] if enabled else [])


def test_missing_links_degrade_readiness(monkeypatch):
    monkeypatch.setattr(main, "check_db_health", lambda: {
        "connected": True, "ingredients_count": 1, "allergens_count": 1,
        "additives_count": 1, "ingredient_allergen_links": 0,
    })
    assert main.readiness_check().status_code == 503


def test_no_production_otp_logging(monkeypatch, caplog):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "RESEND_API_KEY", "")
    with caplog.at_level(logging.DEBUG), pytest.raises(ServiceUnavailableError):
        email_service.send_password_reset_otp(
            to_email="example@foodlence.test", display_name="Test", otp="476918"
        )
    assert "476918" not in caplog.text
