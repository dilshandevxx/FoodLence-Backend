"""Ingredient segment classifier wrapping the calibrated ML pipeline."""
from __future__ import annotations
from typing import Any
from ml.inference import _matching_text
from .model_loader import get_model
from app.core.config import settings

def classify(segments: list[str]) -> list[dict[str, Any]]:
    """Classify ingredient text segments and attach confidence/version metadata."""
    if not segments:
        return []
    bundle = get_model()
    model = bundle["pipeline"]
    model_inputs = [_matching_text(text) for text in segments]
    probabilities = model.predict_proba(model_inputs)
    labels = list(model.classes_)
    threshold = settings.CONFIDENCE_THRESHOLD
    predictions = []
    for text, scores in zip(segments, probabilities):
        index = int(scores.argmax())
        confidence = float(scores[index])
        predictions.append({
            "text": text,
            "label": labels[index],
            "confidence": confidence,
            "is_low_confidence": confidence < threshold,
            "threshold": threshold,
            "model_version": bundle["metadata"]["version"],
            "confidence_is_calibrated": True,
            "model_class_scope": bundle["classes"],
        })
    return predictions

