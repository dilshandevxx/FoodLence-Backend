"""Shared pytest fixtures for FoodLence API integration and security tests."""
from __future__ import annotations

import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.v1.deps import analyze_rate_limiter, auth_rate_limiter
from app.db.session import SessionLocal
from app.main import app


@pytest.fixture(autouse=True)
def reset_rate_limiters() -> Generator[None, None, None]:
    auth_rate_limiter.reset()
    analyze_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()
    analyze_rate_limiter.reset()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def cleanup_users() -> Generator[list[str], None, None]:
    """Track created test user emails and cascade-delete them after each test."""
    emails: list[str] = []
    yield emails
    if emails:
        with SessionLocal() as db:
            db.execute(
                text("DELETE FROM app.users WHERE lower(email) = ANY(:emails)"),
                {"emails": [e.lower() for e in emails]},
            )
            db.commit()


def make_test_email(prefix: str = "test") -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@foodlence.test"
