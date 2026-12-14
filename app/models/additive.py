"""ORM models for kb.additive_categories and kb.additive_details."""
from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.ingredient import Ingredient


class AdditiveCategory(Base):
    __tablename__ = "additive_categories"
    __table_args__ = {"schema": "kb"}

    additive_category_id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class AdditiveDetail(Base):
    __tablename__ = "additive_details"
    __table_args__ = {"schema": "kb"}

    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb.ingredients.ingredient_id", ondelete="CASCADE"),
        primary_key=True,
    )
    e_number: Mapped[str | None] = mapped_column(String(15), unique=True)
    additive_category_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("kb.additive_categories.additive_category_id"),
        nullable=False,
    )
    concern_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)

    ingredient: Mapped["Ingredient"] = relationship(back_populates="additive_detail")
    category: Mapped["AdditiveCategory"] = relationship()
