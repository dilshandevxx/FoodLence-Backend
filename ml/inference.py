"""OCR text segmentation and lazy joblib inference for FoodLence."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

DEFAULT_MODEL = Path(__file__).resolve().parent / "models" / "ingredient_classifier_116_recall_calibrated.joblib"
PRECAUTION = re.compile(r"\b(?:may\s+contain|traces?\s+of|processed\s+in\s+a\s+facility\s+that\s+also\s+handles?)\b", re.I)
START = re.compile(r"\bingredients?\s*[:\-]", re.I)
STOP = re.compile(r"\b(?:nutrition(?:al)?\s+(?:facts|information)|storage\s+instructions|best\s+before|manufactured\s+by)\b", re.I)
_BUNDLE: dict[str, Any] | None = None


def load_model(model_path: str | Path | None = None) -> dict[str, Any]:
    """Load and cache the calibrated sklearn bundle only when inference is requested."""
    global _BUNDLE
    if _BUNDLE is not None and model_path is None:
        return _BUNDLE
    try:
        import joblib
    except ImportError as exc:
        raise RuntimeError("Install scikit-learn and joblib to run FoodLence inference") from exc
    configured = model_path or os.getenv("FOODLENCE_MODEL_PATH") or DEFAULT_MODEL
    path = Path(configured)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    if not path.is_file():
        raise FileNotFoundError(f"FoodLence classifier artifact was not found: {path}")
    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or not {"pipeline", "classes", "metadata"}.issubset(bundle):
        raise ValueError("FoodLence model artifact must contain pipeline, classes, and metadata")
    metadata = bundle["metadata"]
    if metadata.get("label_contract") != "kb.ingredients.slug":
        raise ValueError("Model label contract is not kb.ingredients.slug")
    if not metadata.get("confidence_is_calibrated"):
        raise ValueError("Backend requires a probability-calibrated model artifact")
    if list(bundle["classes"]) != sorted(bundle["classes"]):
        raise ValueError("Model class list must be sorted and deterministic")
    if model_path is None:
        _BUNDLE = bundle
    return bundle


def segment(ocr_text: str) -> list[str]:
    if not isinstance(ocr_text, str) or not ocr_text.strip():
        return []
    match = START.search(ocr_text)
    text = ocr_text[match.end():] if match else ocr_text
    stop = STOP.search(text)
    if stop:
        text = text[:stop.start()]
    text = re.sub(r"[\r\n]+", ", ", text)
    return [part.strip(" .:\t") for part in re.split(r"[,;()]", text) if part.strip(" .:\t")]


def is_precautionary(text: str) -> bool:
    return bool(PRECAUTION.search(text or ""))


def predict_ingredients(ocr_text: str, threshold: float = 0.90) -> list[dict[str, Any]]:
    segments = segment(ocr_text)
    if not segments:
        return []
    bundle = load_model()
    pipeline = bundle["pipeline"]
    probabilities = pipeline.predict_proba(segments)
    labels = list(pipeline.classes_)
    result = []
    for text, row in zip(segments, probabilities):
        index = int(row.argmax())
        confidence = float(row[index])
        result.append({
            "raw_segment": text,
            "predicted_entity": str(labels[index]),
            "confidence": round(confidence, 4),
            "is_low_confidence": confidence < threshold,
            "is_precautionary": is_precautionary(text),
            "model_version": bundle["metadata"]["version"],
        })
    return result
