"""Pluggable ingredient analyzer engine (Deterministic KB now, Hybrid ML+KB drop-in later)."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.config import settings
from app.knowledge_base.exact_matcher import KBMatchResult, match_ingredient_text

logger = logging.getLogger("foodlence.analyzer")

_START_RE = re.compile(r"\bingredients?\s*[:\-]\s*", re.IGNORECASE)
_STOP_RE = re.compile(
    r"\b(?:nutrition(?:al)?\s+(?:facts|information)|storage\s+instructions|best\s+before|manufactured\s+by|net\s+weight)\b",
    re.IGNORECASE,
)
_PRECAUTION_HEADER_RE = re.compile(
    r"(?:^|[.\n;])\s*(?:allergy\s+advice\s*[:\-]\s*)?"
    r"(?P<clause>(?:may\s+contain(?:\s+traces?\s+of)?|contains?\s+traces?\s+of|"
    r"processed\s+in\s+a\s+facility\s+that\s+(?:also\s+)?handles?|"
    r"manufactured\s+on\s+(?:shared\s+)?equipment\s+(?:that\s+also\s+processes?|with))\b[^.\n]*)",
    re.IGNORECASE,
)
_PRECAUTION_PREFIX_RE = re.compile(
    r"^(?:allergy\s+advice\s*[:\-]\s*)?"
    r"(?:may\s+contain(?:\s+traces?\s+of)?|contains?\s+traces?\s+of|"
    r"processed\s+in\s+a\s+facility\s+that\s+(?:also\s+)?handles?|"
    r"manufactured\s+on\s+(?:shared\s+)?equipment\s+(?:that\s+also\s+processes?|with))\s*[:\-]?\s*",
    re.IGNORECASE,
)
_CONTAINS_DECLARED_RE = re.compile(
    r"(?:^|[.\n;])\s*(?:allergen\s+info(?:rmation)?\s*[:\-]\s*)?contains\s*[:\-]\s*(?P<items>[^.\n]+)",
    re.IGNORECASE,
)
_ENUMBER_RE = re.compile(r"\bE\s?\d{3,4}[a-z]?\b", re.IGNORECASE)


@dataclass(slots=True)
class ParsedSegment:
    detected_text: str
    position_index: int
    nesting_depth: int = 0
    is_precautionary: bool = False


@dataclass(slots=True)
class AnalyzedSegment:
    segment: ParsedSegment
    matches: list[KBMatchResult] = field(default_factory=list)


@dataclass(slots=True)
class AnalysisOutput:
    segments: list[AnalyzedSegment]
    engine_mode: str  # 'kb_deterministic' | 'ml_hybrid' | 'kb_fallback_after_ml_error'
    ml_model_version: str | None
    model_confidence: float | None
    is_low_confidence: bool


def _split_top_level(text: str) -> list[str]:
    """Split ingredient text on commas/semicolons while preserving nested parentheses."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in text:
        if ch in "([":
            depth += 1
            buf.append(ch)
        elif ch in ")]":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch in ",;" and depth == 0:
            chunk = "".join(buf).strip(" .:\t\r\n")
            if chunk:
                parts.append(chunk)
            buf.clear()
        else:
            buf.append(ch)
    tail = "".join(buf).strip(" .:\t\r\n")
    if tail:
        parts.append(tail)
    return parts


def _expand_part(part: str, is_precautionary: bool) -> list[tuple[str, int, bool]]:
    """Expand a top-level fragment and any nested parenthetical sub-ingredients."""
    cleaned = re.sub(r"\s+", " ", part).strip(" .:\t")
    if not cleaned:
        return []

    # Strip leading connectors like "and " in precautionary lists ("peanuts and soy")
    if is_precautionary:
        sub_items = re.split(r"\s*(?:,|;|\band\b|\bor\b)\s*", cleaned, flags=re.IGNORECASE)
        out: list[tuple[str, int, bool]] = []
        for item in sub_items:
            token = item.strip(" .:\t()")
            if token:
                out.append((token, 0, True))
        return out

    # Check parenthetical expressions, e.g. "Sodium benzoate (E211)" or "Chocolate (sugar, soy lecithin)"
    paren_match = re.match(r"^([^()]+?)\s*\((.+)\)\s*$", cleaned)
    if not paren_match:
        return [(cleaned, 0, False)]

    outer = paren_match.group(1).strip(" .:\t")
    inner = paren_match.group(2).strip(" .:\t")
    results: list[tuple[str, int, bool]] = []

    # Keep the full phrase if it's a compact qualifier like "lecithin (soy)" or "vegetable oil (palm)"
    inner_parts = _split_top_level(inner)
    if len(inner_parts) == 1 and len(inner.split()) <= 2:
        results.append((cleaned, 0, False))
        # Also include inner token if it's an E-number or distinct qualifier so it matches accurately
        if _ENUMBER_RE.fullmatch(inner) or inner.lower() not in outer.lower():
            results.append((inner, 1, False))
    else:
        if outer:
            results.append((outer, 0, False))
        for sub in inner_parts:
            sub_clean = sub.strip(" .:\t")
            if sub_clean:
                results.append((sub_clean, 1, False))
    return results


def segment_label_text(raw_ocr_text: str) -> list[ParsedSegment]:
    """Parse raw OCR or manually typed food label text into structured ingredient fragments."""
    if not raw_ocr_text or not raw_ocr_text.strip():
        return []

    text = raw_ocr_text.replace("\r\n", "\n").replace("\r", "\n").strip()

    # Cut off trailing non-ingredient sections (nutrition table, storage, etc.)
    stop_match = _STOP_RE.search(text)
    if stop_match:
        text = text[: stop_match.start()].strip()

    precautionary_items: list[tuple[str, int, bool]] = []
    declared_extra: list[tuple[str, int, bool]] = []

    # Extract precautionary clauses first so they are never mixed with declared ingredients
    def _extract_precaution(match: re.Match[str]) -> str:
        clause = match.group("clause")
        stripped = _PRECAUTION_PREFIX_RE.sub("", clause).strip(" .:\t")
        if stripped:
            precautionary_items.extend(_expand_part(stripped, is_precautionary=True))
        return " "

    working = _PRECAUTION_HEADER_RE.sub(_extract_precaution, text)

    # Extract explicit "Contains: milk, soy" declarations as declared ingredients
    def _extract_declared_contains(match: re.Match[str]) -> str:
        items_str = match.group("items")
        for sub in re.split(r"\s*(?:,|;|\band\b)\s*", items_str, flags=re.IGNORECASE):
            token = sub.strip(" .:\t()")
            if token:
                declared_extra.append((token, 0, False))
        return " "

    working = _CONTAINS_DECLARED_RE.sub(_extract_declared_contains, working)

    # Strip leading "Ingredients:" prefix if present
    start_match = _START_RE.search(working)
    if start_match:
        working = working[start_match.end() :]

    working = re.sub(r"\n+", ", ", working).strip()

    raw_items: list[tuple[str, int, bool]] = []
    for part in _split_top_level(working):
        raw_items.extend(_expand_part(part, is_precautionary=False))
    raw_items.extend(declared_extra)
    raw_items.extend(precautionary_items)

    # Deduplicate adjacent/identical entries while preserving order and precaution distinction
    seen: set[tuple[str, bool]] = set()
    segments: list[ParsedSegment] = []
    for text_val, depth, is_prec in raw_items:
        truncated = text_val[:300].strip()
        if not truncated:
            continue
        key = (truncated.lower(), is_prec)
        if key in seen:
            continue
        seen.add(key)
        segments.append(
            ParsedSegment(
                detected_text=truncated,
                position_index=len(segments),
                nesting_depth=min(depth, 5),
                is_precautionary=is_prec,
            )
        )
    return segments


class AnalyzerPort(Protocol):
    """Contract between the FastAPI service layer and the underlying NLP/KB matcher."""

    def analyze(self, db: Session, raw_ocr_text: str) -> AnalysisOutput: ...


class DeterministicKBAnalyzer:
    """Deterministic 3-stage KB matcher (exact -> curated alias/E-number -> pg_trgm fuzzy)."""

    def __init__(self, fuzzy_threshold: float | None = None) -> None:
        self.fuzzy_threshold = (
            fuzzy_threshold if fuzzy_threshold is not None else settings.FUZZY_MATCH_THRESHOLD
        )

    def _match_single_fragment(self, db: Session, detected_text: str) -> list[KBMatchResult]:
        # 1. Try direct match via PostgreSQL kb.fn_match_ingredient
        direct = match_ingredient_text(
            db,
            detected_text,
            fuzzy_threshold=self.fuzzy_threshold,
            max_results=3,
        )
        if direct:
            return [direct[0]]

        # 2. If parenthetical qualifier failed as a whole (e.g., "Lecithin (soy)" -> "soy lecithin" or "E211"),
        # try reordered & E-number extraction before giving up.
        candidates: list[str] = []
        e_match = _ENUMBER_RE.search(detected_text)
        if e_match:
            candidates.append(e_match.group(0).replace(" ", ""))

        paren = re.match(r"^([^()]+?)\s*\(([^()]+)\)\s*$", detected_text)
        if paren:
            outer = paren.group(1).strip()
            inner = paren.group(2).strip()
            candidates.append(f"{inner} {outer}")
            candidates.append(outer)
            candidates.append(inner)

        collected: dict[str, KBMatchResult] = {}
        for candidate in candidates:
            hits = match_ingredient_text(
                db,
                candidate,
                fuzzy_threshold=self.fuzzy_threshold,
                max_results=1,
            )
            if hits:
                best = hits[0]
                if best.slug not in collected or best.match_score > collected[best.slug].match_score:
                    collected[best.slug] = best
                # Exact/alias reordered match like "soy lecithin" is definitive
                if best.match_method in ("exact", "alias") and candidate == f"{paren.group(2).strip()} {paren.group(1).strip()}" if paren else False:
                    return [best]
        return list(collected.values())

    def analyze(self, db: Session, raw_ocr_text: str) -> AnalysisOutput:
        segments = segment_label_text(raw_ocr_text)
        analyzed: list[AnalyzedSegment] = []
        scores: list[float] = []
        has_fuzzy_low = False

        for seg in segments:
            matches = self._match_single_fragment(db, seg.detected_text)
            analyzed.append(AnalyzedSegment(segment=seg, matches=matches))
            if matches:
                top_score = max(m.match_score for m in matches)
                scores.append(top_score)
                if top_score < settings.CONFIDENCE_THRESHOLD:
                    has_fuzzy_low = True

        avg_conf = round(sum(scores) / len(scores), 4) if scores else 0.0
        unmatched_exists = any(len(a.matches) == 0 for a in analyzed)
        is_low_conf = (not segments) or unmatched_exists or has_fuzzy_low or avg_conf < settings.CONFIDENCE_THRESHOLD

        return AnalysisOutput(
            segments=analyzed,
            engine_mode="kb_deterministic",
            ml_model_version=None,
            model_confidence=avg_conf if scores else None,
            is_low_confidence=is_low_conf,
        )


class HybridMLKBAnalyzer:
    """Hybrid analyzer: runs DistilBERT ML first, falls back to DeterministicKBAnalyzer on low confidence/error."""

    def __init__(self) -> None:
        self._kb_fallback = DeterministicKBAnalyzer()

    def analyze(self, db: Session, raw_ocr_text: str) -> AnalysisOutput:
        if not settings.ML_ENABLED:
            return self._kb_fallback.analyze(db, raw_ocr_text)

        try:
            from app.nlp.classifier import classify
            from app.nlp.model_loader import get_model_metadata
            from app.knowledge_base.exact_matcher import resolve_ingredients_by_slugs

            segments = segment_label_text(raw_ocr_text)
            if not segments:
                return self._kb_fallback.analyze(db, raw_ocr_text)

            ml_preds = classify([s.detected_text for s in segments])
            slugs = [p["label"] for p in ml_preds if p.get("label")]
            resolved_map = resolve_ingredients_by_slugs(db, slugs)

            analyzed: list[AnalyzedSegment] = []
            scores: list[float] = []
            low_conf = False

            for seg, pred in zip(segments, ml_preds):
                prob = float(pred.get("confidence", 0.0))
                label = str(pred.get("label", ""))
                # Definite database exact/alias matches take precedence over an ML guess.
                kb_matches = self._kb_fallback._match_single_fragment(db, seg.detected_text)
                definitive = next((m for m in kb_matches if m.match_method in ("exact", "alias")), None)
                if definitive is not None:
                    analyzed.append(AnalyzedSegment(segment=seg, matches=[definitive]))
                    scores.append(definitive.match_score)
                elif prob >= settings.CONFIDENCE_THRESHOLD and label in resolved_map:
                    res = resolved_map[label]
                    analyzed.append(
                        AnalyzedSegment(
                            segment=seg,
                            matches=[
                                KBMatchResult(
                                    ingredient_id=res.ingredient_id,
                                    slug=res.slug,
                                    canonical_name=res.canonical_name,
                                    match_method="model",
                                    match_score=round(prob, 4),
                                )
                            ],
                        )
                    )
                    scores.append(prob)
                else:
                    analyzed.append(AnalyzedSegment(segment=seg, matches=kb_matches))
                    if kb_matches:
                        top = max(m.match_score for m in kb_matches)
                        scores.append(top)
                        if top < settings.CONFIDENCE_THRESHOLD:
                            low_conf = True
                    else:
                        low_conf = True

            avg_conf = round(sum(scores) / len(scores), 4) if scores else None
            model_version = get_model_metadata().get("version")
            return AnalysisOutput(
                segments=analyzed,
                engine_mode="ml_hybrid",
                ml_model_version=model_version,
                model_confidence=avg_conf,
                is_low_confidence=low_conf or (avg_conf is not None and avg_conf < settings.CONFIDENCE_THRESHOLD),
            )
        except Exception as exc:
            logger.warning(
                "ML analyzer unavailable (%s); degrading gracefully to DeterministicKBAnalyzer.",
                exc,
            )
            fallback = self._kb_fallback.analyze(db, raw_ocr_text)
            fallback.engine_mode = "kb_fallback_after_ml_error"
            return fallback


def get_analyzer() -> AnalyzerPort:
    """Factory returning the configured analyzer implementation."""
    return HybridMLKBAnalyzer() if settings.ML_ENABLED else DeterministicKBAnalyzer()
