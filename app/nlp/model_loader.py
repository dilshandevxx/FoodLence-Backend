from __future__ import annotations

from typing import Any

from app.core.config import settings
from ml.inference import load_model

_resources: dict[str, Any] | None = None


def get_model() -> dict[str, Any]:
    global _resources
    if _resources is None:
        _resources = load_model(settings.ML_MODEL_PATH)
    return _resources


def get_model_metadata() -> dict[str, Any]:
    return dict(get_model()["metadata"])


def warm_up() -> bool:
    bundle = get_model()
    bundle["pipeline"].predict_proba(["milk"])
    return True


def reset_model_cache() -> None:
    global _resources
    _resources = None

