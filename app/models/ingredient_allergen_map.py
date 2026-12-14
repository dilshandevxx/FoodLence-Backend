"""ORM model for kb.ingredient_allergens."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.allergen import AllergenGroup
    from app.models.ingredient import Ingredient

ALLERGEN_CERTAINTY_ENUM = ENUM(
    "definite",
    "probable",
    "possible",
    name="allergen_certainty",
    schema="kb",
    create_type=False,
)

SOURCE_AUTHORITY_ENUM = ENUM(
    "FDA",
    "EFSA",
    "CODEX",
    "MANUFACTURER",
    "TEAM_REVIEW",
    name="source_authority",
    schema="kb",
    create_type=False,
)


class IngredientAllergen(Base):
    __tablename__ = "ingredient_allergens"
    __table_args__ = {"schema": "kb"}

    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb.ingredients.ingredient_id", ondelete="CASCADE"),
        primary_key=True,
    )
    allergen_group_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("kb.allergen_groups.allergen_group_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    certainty: Mapped[str] = mapped_column(
        ALLERGEN_CERTAINTY_ENUM, nullable=False, default="definite"
    )
    source: Mapped[str] = mapped_column(
        SOURCE_AUTHORITY_ENUM, nullable=False, default="TEAM_REVIEW"
    )
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    ingredient: Mapped["Ingredient"] = relationship(back_populates="allergen_links")
    allergen_group: Mapped["AllergenGroup"] = relationship()
