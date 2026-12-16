"""Standalone OCR text segmentation and ML ingredient classification pipeline."""
from __future__ import annotations
from ml.inference import is_precautionary, segment
from app.core.config import settings
from .classifier import classify
from .confidence import assess

def analyze(ocr_text: str) -> list[dict]:
    """Segment raw OCR text and return per-segment predictions with confidence flags."""
    predictions = classify(segment(ocr_text))
    return [{"raw_segment": item["text"], "predicted_entity": item["label"], **assess(item["confidence"], settings.CONFIDENCE_THRESHOLD), "is_precautionary": is_precautionary(item["text"]), "model_version": item["model_version"]} for item in predictions]

