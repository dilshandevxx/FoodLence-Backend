"""SQLAlchemy declarative base for all FoodLence ORM models."""
from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared SQLAlchemy 2.0 base class across kb and app schemas."""
