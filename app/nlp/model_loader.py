"""Lazy loader and in-memory cache for the serialized ML ingredient model."""
from __future__ import annotations

from typing import Any

from app.core.config import settings
from ml.inference import load_model

_resources: dict[str, Any] | None = None


def get_model() -> dict[str, Any]:
    """Load and cache the configured ML model bundle on first access."""
    global _resources
    if _resources is None:
        _resources = load_model(settings.ML_MODEL_PATH)
    return _resources


def get_model_metadata() -> dict[str, Any]:
    """Return a shallow copy of the loaded model bundle's metadata."""
    return dict(get_model()["metadata"])


def warm_up() -> bool:
    """Run a single dummy inference to warm up the cached model pipeline."""
    bundle = get_model()
    bundle["pipeline"].predict_proba(["milk"])
    return True


def reset_model_cache() -> None:
    """Clear the cached ML model bundle so it reloads on next access."""
    global _resources
    _resources = None

