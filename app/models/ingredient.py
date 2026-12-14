"""ORM models for kb.ingredients and kb.ingredient_aliases."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, FetchedValue, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.additive import AdditiveDetail
    from app.models.ingredient_allergen_map import IngredientAllergen

INGREDIENT_TYPE_ENUM = ENUM(
    "allergen_source",
    "additive",
    "neutral",
    name="ingredient_type",
    schema="kb",
    create_type=False,
)


class Ingredient(Base):
    __tablename__ = "ingredients"
    __table_args__ = {"schema": "kb"}

    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    normalised_name: Mapped[str | None] = mapped_column(
        Text, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )
    ingredient_type: Mapped[str] = mapped_column(INGREDIENT_TYPE_ENUM, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    additive_detail: Mapped["AdditiveDetail | None"] = relationship(
        back_populates="ingredient", uselist=False
    )
    allergen_links: Mapped[list["IngredientAllergen"]] = relationship(
        back_populates="ingredient"
    )
    aliases: Mapped[list["IngredientAlias"]] = relationship(back_populates="ingredient")


class IngredientAlias(Base):
    __tablename__ = "ingredient_aliases"
    __table_args__ = {"schema": "kb"}

    alias_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb.ingredients.ingredient_id", ondelete="CASCADE"),
        nullable=False,
    )
    alias_text: Mapped[str] = mapped_column(String(255), nullable=False)
    normalised_alias: Mapped[str | None] = mapped_column(
        Text, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )
    is_curated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    ingredient: Mapped["Ingredient"] = relationship(back_populates="aliases")
