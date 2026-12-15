"""ORM models for app.scans, app.scan_ingredients, and app.scan_matches."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    FetchedValue,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.ingredient import Ingredient
    from app.models.user import User

MATCH_METHOD_ENUM = ENUM(
    "model", "exact", "alias", "fuzzy", name="match_method", schema="app", create_type=False
)
SAFETY_RESULT_ENUM = ENUM(
    "safe", "caution", "unsafe", name="safety_result", schema="app", create_type=False
)
SCAN_STATUS_ENUM = ENUM(
    "completed", "failed", name="scan_status", schema="app", create_type=False
)
OCR_ENGINE_ENUM = ENUM(
    "mlkit_ondevice", "manual_entry", name="ocr_engine", schema="app", create_type=False
)
PLATFORM_ENUM = ENUM(
    "android", "ios", name="platform", schema="app", create_type=False
)


class Scan(Base):
    __tablename__ = "scans"
    __table_args__ = {"schema": "app"}

    scan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app.users.user_id", ondelete="CASCADE"), nullable=False
    )
    profile_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    product_name: Mapped[str | None] = mapped_column(String(150))
    raw_ocr_text: Mapped[str] = mapped_column(Text, nullable=False)
    ocr_engine: Mapped[str] = mapped_column(
        OCR_ENGINE_ENUM, nullable=False, default="mlkit_ondevice"
    )
    ocr_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    model_confidence: Mapped[float | None] = mapped_column(Float)
    ml_model_version: Mapped[str | None] = mapped_column(String(128))
    safety_result: Mapped[str | None] = mapped_column(SAFETY_RESULT_ENUM)
    is_low_confidence: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    device_platform: Mapped[str | None] = mapped_column(PLATFORM_ENUM)
    processing_ms: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(SCAN_STATUS_ENUM, nullable=False, default="completed")
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="scans")
    ingredients: Mapped[list["ScanIngredient"]] = relationship(
        back_populates="scan",
        cascade="all, delete-orphan",
        order_by="ScanIngredient.position_index",
    )


class ScanIngredient(Base):
    __tablename__ = "scan_ingredients"
    __table_args__ = {"schema": "app"}

    scan_ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    scan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app.scans.scan_id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app.scan_ingredients.scan_ingredient_id", ondelete="CASCADE")
    )
    position_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    nesting_depth: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    detected_text: Mapped[str] = mapped_column(String(300), nullable=False)
    normalised_text: Mapped[str | None] = mapped_column(
        Text, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )
    is_precautionary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    scan: Mapped["Scan"] = relationship(back_populates="ingredients")
    matches: Mapped[list["ScanMatch"]] = relationship(
        back_populates="scan_ingredient", cascade="all, delete-orphan"
    )


class ScanMatch(Base):
    __tablename__ = "scan_matches"
    __table_args__ = {"schema": "app"}

    match_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    scan_ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("app.scan_ingredients.scan_ingredient_id", ondelete="CASCADE"),
        nullable=False,
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kb.ingredients.ingredient_id", ondelete="CASCADE"),
        nullable=False,
    )
    match_method: Mapped[str] = mapped_column(MATCH_METHOD_ENUM, nullable=False)
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    scan_ingredient: Mapped["ScanIngredient"] = relationship(back_populates="matches")
    ingredient: Mapped["Ingredient"] = relationship()
