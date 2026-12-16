"""User report and administrator review contracts."""
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool


class FeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    report: str = Field(min_length=5, max_length=1000)


class FeedbackResponse(BaseModel):
    feedback_id: UUID
    scan_ingredient_id: UUID
    status: str
    created_at: str


class FeedbackReview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    accepted: StrictBool
    reason: str = Field(min_length=5, max_length=1000)
    corrected_ingredient_id: UUID | None = None


class FeedbackPage(BaseModel):
    items: list[dict]
    page: int
    has_more: bool
    counts: dict[str, int]
