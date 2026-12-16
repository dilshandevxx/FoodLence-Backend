"""PostgreSQL / Neon SQLAlchemy engine, session factory, and health probe."""
from __future__ import annotations

import time
from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=settings.DB_POOL_RECYCLE,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy session and ensure deterministic cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_health() -> dict[str, Any]:
    """Probe PostgreSQL connectivity, latency, and seeded KB counts."""
    started = time.perf_counter()
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
        ing_count = db.execute(
            text("SELECT count(*) FROM kb.ingredients WHERE is_active")
        ).scalar_one()
        alg_count = db.execute(
            text("SELECT count(*) FROM kb.allergen_groups WHERE is_active")
        ).scalar_one()
        add_count = db.execute(
            text("SELECT count(*) FROM kb.additive_details")
        ).scalar_one()
        mapping_count = db.execute(
            text("SELECT count(*) FROM kb.ingredient_allergens")
        ).scalar_one()
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    return {
        "connected": True,
        "latency_ms": latency_ms,
        "ingredients_count": int(ing_count),
        "allergens_count": int(alg_count),
        "additives_count": int(add_count),
        "ingredient_allergen_links": int(mapping_count),
    }
