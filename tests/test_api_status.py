"""Unit tests for API v1 status, schema validation, JWT helpers, and label segmentation."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.api.v1.router import api_status
from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, decode_access_token, get_token_subject
from app.knowledge_base.allergen_engine import segment_label_text
from app.nlp.confidence import assess
from app.schemas.ingredient import IngredientParseRequest
from app.schemas.profile import ProfileCreateRequest


def test_api_status_payload() -> None:
    res = api_status()
    assert res["status"] == "active"
    assert res["service"] == settings.PROJECT_NAME
    assert res["api_version"] == "v1"
    assert res["version"] == settings.VERSION


def test_parse_request_and_profile_name_whitespace_validation() -> None:
    parsed = IngredientParseRequest(raw_text="  Wheat flour, Sugar  ")
    assert parsed.raw_text == "Wheat flour, Sugar"

    with pytest.raises(ValidationError):
        IngredientParseRequest(raw_text="   ")

    profile = ProfileCreateRequest(profile_name="  Family Primary  ")
    assert profile.profile_name == "Family Primary"

    with pytest.raises(ValidationError):
        ProfileCreateRequest(profile_name="   ")


def test_get_token_subject_valid_and_invalid() -> None:
    token, expires_in = create_access_token("user-123")
    assert expires_in > 0
    assert decode_access_token(token)["sub"] == "user-123"
    assert get_token_subject(token) == "user-123"
    assert get_token_subject("not-a-valid-jwt") is None

    with pytest.raises(UnauthorizedError):
        decode_access_token("not-a-valid-jwt")


def test_segment_label_text_and_confidence_assess() -> None:
    segments = segment_label_text(
        "Ingredients: Wheat flour, Chocolate (sugar, soy lecithin). May contain peanuts."
    )
    texts = [s.detected_text.lower() for s in segments]
    assert "wheat flour" in texts
    assert "soy lecithin" in texts
    assert any(s.is_precautionary and "peanuts" in s.detected_text.lower() for s in segments)

    low = assess(0.45, threshold=0.90)
    assert low["is_low_confidence"] is True
    assert low["confidence"] == 0.45

    clamped = assess(1.5, threshold=0.90)
    assert clamped["confidence"] == 1.0
    assert clamped["is_low_confidence"] is False
