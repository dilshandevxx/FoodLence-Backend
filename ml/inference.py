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
CONTAINS = re.compile(r"\bcontains?\s*[:\-]\s*([^.;\n]+)", re.I)
PRECAUTION_CLAUSE = re.compile(
    r"\b(?P<header>may\s+contain(?:\s+traces?\s+of)?|traces?\s+of|"
    r"processed\s+in\s+a\s+facility\s+that\s+also\s+handles?)\s*[:\-]?\s*"
    r"(?P<items>[^.;\n]+)", re.I
)
QUANTITY = re.compile(r"(?<!\w)(?:\d+(?:[.,]\d+)?\s*%|\d+(?:[.,]\d+)?\s*(?:mg|g|kg|ml|l)\b)", re.I)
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
    """Extract ingredient and declaration phrases while preserving bracket groups.

    Commas/semicolons split only at the top level. A line break is treated as an
    item boundary unless it is a hyphenated or lowercase word continuation.
    Explicit Contains declarations are ordinary declarations; may-contain and
    traces clauses retain their marker so ``is_precautionary`` can identify them.
    """
    if not isinstance(ocr_text, str) or not ocr_text.strip():
        return []
    text = ocr_text.replace("\r\n", "\n").replace("\r", "\n")

    # Pull declarations out before parsing the main ingredient block.
    precautionary: list[str] = []
    def take_precaution(match: re.Match[str]) -> str:
        items = match.group("items").strip(" .,:;\t")
        if items:
            header = " ".join(match.group("header").split())
            if header.casefold().startswith("may contain"):
                header = "May contain"
            precautionary.append(f"{header}: {items}")
        return " "
    text = PRECAUTION_CLAUSE.sub(take_precaution, text)

    declared: list[str] = []
    def take_contains(match: re.Match[str]) -> str:
        items = match.group(1).strip(" .,:;\t")
        if items:
            declared.append(items)
        return " "
    text = CONTAINS.sub(take_contains, text)

    start = START.search(text)
    if start:
        text = text[start.end():]
    stop = STOP.search(text)
    if stop:
        text = text[:stop.start()]

    lines = [line.strip() for line in text.split("\n") if line.strip()]
    joined: list[str] = []
    for line in lines:
        if not joined:
            joined.append(line)
        elif joined[-1].endswith("-"):
            joined[-1] = joined[-1][:-1] + line
        elif line[:1].islower():
            joined[-1] += " " + line
        else:
            joined.append(line)

    main = ", ".join(joined)
    # Split delimiters only when not nested in () or [].
    phrases: list[str] = []
    buffer: list[str] = []
    depth = 0
    for char in main:
        if char in "([":
            depth += 1
        elif char in ")]":
            depth = max(0, depth - 1)
        if char in ",;" and depth == 0:
            phrase = "".join(buffer).strip(" .:\t-*•")
            if phrase:
                phrases.append(phrase)
            buffer = []
        else:
            buffer.append(char)
    phrase = "".join(buffer).strip(" .:\t-*•")
    if phrase:
        phrases.append(phrase)
    for declaration in declared:
        phrases.extend(p.strip(" .:\t") for p in _split_top_level(declaration) if p.strip(" .:\t"))
    phrases.extend(precautionary)
    return phrases


def _matching_text(text: str) -> str:
    """Remove standalone amounts for model matching while preserving display text."""
    value = QUANTITY.sub(" ", text)
    value = re.sub(r"\(\s*\)|\[\s*\]", " ", value)
    value = re.sub(r"\s+([,;])", r"\1", value)
    return " ".join(value.split()).strip(" ,;:")


def _split_top_level(text: str) -> list[str]:
    parts: list[str] = []
    buffer: list[str] = []
    depth = 0
    for char in text:
        if char in "([":
            depth += 1
        elif char in ")]":
            depth = max(0, depth - 1)
        if char in ",;" and depth == 0:
            parts.append("".join(buffer).strip())
            buffer = []
        else:
            buffer.append(char)
    parts.append("".join(buffer).strip())
    return parts


def is_precautionary(text: str) -> bool:
    return bool(PRECAUTION.search(text or ""))


def predict_ingredients(ocr_text: str, threshold: float = 0.90) -> list[dict[str, Any]]:
    segments = segment(ocr_text)
    if not segments:
        return []
    bundle = load_model()
    pipeline = bundle["pipeline"]
    model_texts = [_matching_text(text) for text in segments]
    probabilities = pipeline.predict_proba(model_texts)
    labels = list(pipeline.classes_)
    result = []
    for text, row in zip(segments, probabilities):
        index = int(row.argmax())
        confidence = float(row[index])
        result.append({
            "raw_segment": text,
            "model_input": model_texts[len(result)],
            "predicted_entity": str(labels[index]),
            "confidence": round(confidence, 4),
            "is_low_confidence": confidence < threshold,
            "is_precautionary": is_precautionary(text),
            "model_version": bundle["metadata"]["version"],
        })
    return result
