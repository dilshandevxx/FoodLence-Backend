"""ORM models for app.profiles, app.profile_allergens, and app.profile_additives."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.allergen import AllergenGroup
    from app.models.ingredient import Ingredient
    from app.models.user import User

SEVERITY_LEVEL_ENUM = ENUM(
    "mild",
    "moderate",
    "severe",
    name="severity_level",
    schema="app",
    create_type=False,
)


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = {"schema": "app"}

    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app.users.user_id", ondelete="CASCADE"), nullable=False
    )
    profile_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="profiles")
    allergens: Mapped[list["ProfileAllergen"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    additives: Mapped[list["ProfileAdditive"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )


class ProfileAllergen(Base):
    __tablename__ = "profile_allergens"
    __table_args__ = {"schema": "app"}

    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("app.profiles.profile_id", ondelete="CASCADE"),
        primary_key=True,
    )
    allergen_group_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("kb.allergen_groups.allergen_group_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    severity: Mapped[str] = mapped_column(
        SEVERITY_LEVEL_ENUM, nullable=False, default="moderate"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    profile: Mapped["Profile"] = relationship(back_populates="allergens")
    allergen_group: Mapped["AllergenGroup"] = relationship()


class ProfileAdditive(Base):
    __tablename__ = "profile_additives"
    __table_args__ = {"schema": "app"}

    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("app.profiles.profile_id", ondelete="CASCADE"),
        primary_key=True,
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb.ingredients.ingredient_id", ondelete="CASCADE"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    profile: Mapped["Profile"] = relationship(back_populates="additives")
    ingredient: Mapped["Ingredient"] = relationship()
