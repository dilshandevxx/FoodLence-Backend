#!/usr/bin/env python3
"""Segment real OCR captures and create conservative, review-only suggestions.

Run from the repository root: python ml/data/preannotate_ocr.py --force
This script never edits raw OCR input or the reviewed annotation CSV.
"""
from __future__ import annotations

import argparse
import ast
import csv
import difflib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from ml.inference import segment  # noqa: E402 - project import after root setup

DATA = ROOT / "ml" / "data"
RAW = DATA / "raw" / "ocr_samples.csv"
ENTITIES = DATA / "entities.csv"
CROSSWALK = DATA / "annotated" / "fl_to_slug_crosswalk.csv"
QUEUE_OUT = DATA / "annotated" / "ocr_phrase_review_queue.csv"
MENTIONS_OUT = DATA / "annotated" / "ocr_preannotated_mentions.csv"

QUEUE_FIELDS = [
    "phrase_key", "sample_text", "occurrence_count", "suggested_label",
    "suggested_fl_class_id", "suggested_entity_type", "is_precautionary",
    "match_tier", "similarity_score", "proposed_slug", "suggested_status",
    "example_raw_ocr", "approved_label", "approved_entity_type",
    "approved_status", "reviewer", "notes", "rationale",
]
MENTION_FIELDS = [
    "sample_id", "source_id", "coco_split", "text", "normalized_text",
    "label", "fl_class_id", "entity_type", "is_precautionary",
    "annotation_status", "suggested_label", "suggested_fl_class_id",
    "suggested_entity_type", "match_tier", "similarity_score", "proposed_slug",
    "suggested_status", "ocr_frequency", "notes", "rationale",
]

PRECAUTION_RE = re.compile(
    r"\b(?:may\s+contain(?:\s+traces\s+of)?|traces?\s+of|"
    r"processed\s+in\s+a\s+facility(?:\s+that)?(?:\s+also)?\s+"
    r"(?:handles?|processes?|manufactures?|uses?))\b\s*[:\-]?",
    re.I,
)
CONTAINS_RE = re.compile(r"\bcontains\s*:\s*", re.I)
INGREDIENT_HEAD_RE = re.compile(r"\bingredients?\s*[:\-]", re.I)
PERCENT_ONLY_RE = re.compile(r"^[\s(\[]*\d+(?:[.,]\d+)?\s*%\s*[*†‡]?[\s)\]]*$")
QUANTITY_RE = re.compile(
    r"(?<!\w)\d+(?:[.,]\d+)?\s*(?:%[*†‡]?|(?:mg|g|kg|ml|l|mcg|µg)\b[*†‡]?)",
    re.I,
)
CODE_RE = re.compile(r"\b(?:e\s*[- ]?\s*\d{3,4}[a-z]?|ins\s*[- ]?\s*\d{3,4}[a-z]?)\b", re.I)
BARE_CODE_RE = re.compile(r"^(\d{3,4}[a-z]?)$", re.I)
STOP_RE = re.compile(
    r"\b(?:nutrition(?:al)?\s+(?:facts|information)|storage\s+instructions|"
    r"best\s+before|manufactured\s+by)\b", re.I,
)

# Standalone additive functional-class headers or label boilerplate (not ingredients themselves).
FUNCTIONAL_HEADER_RE = re.compile(
    r"^(?:"
    r"(?:contains\s+(?:permitted|added)\s+(?:class\s+[ivx]+\s+)?)?"
    r"(?:emulsifier|emulsifir|emulsifiers|stabiliser|stabilisers|stabilizer|stabilizers|"
    r"preservative|preservatives|antioxidant|antioxidants|acidity\s+regulator|acidity\s+regulators|"
    r"acid\s+regulator|acid\s+regulators|raising\s+agent|raising\s+agents|leavening|leavening\s+agents?|"
    r"thickener|thickeners|colour|colours|color|colors|synthetic\s+food\s+colours?|"
    r"sweetener|sweeteners|flavour\s+enhancer|flavour\s+enhancers|flavor\s+enhancer|flavor\s+enhancers|"
    r"anti[- ]?caking\s+agent|anti[- ]?caking\s+agents|humectant|humectants|"
    r"glazing\s+agent|glazing\s+agents|bulking\s+agent|bulking\s+agents|"
    r"flavouring\s+substances?|flavoring\s+substances?|artificial\s+flavours?|natural\s+flavours?|"
    r"permitted\s+flavours?|nature\s+identical\s+flavouring\s+substances?)"
    r")$",
    re.I,
)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def json_list(value: str) -> list[str]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        try:
            parsed = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return []
    return [str(x) for x in parsed] if isinstance(parsed, list) else []


def normalize(text: str) -> str:
    """Normalize match text, removing standalone quantities but not source text."""
    value = unicodedata.normalize("NFKC", text or "").casefold()
    value = QUANTITY_RE.sub(" ", value)
    value = value.replace("%", " ")
    value = re.sub(r"[\[\]{}()_*†‡]", " ", value)
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def clean_phrase(raw: str) -> str:
    return re.sub(r"\s+", " ", (raw or "").strip(" \t\r\n.,:;-"))


def _split_balanced(text: str) -> list[str]:
    """Split on comma/semicolon/bracket separators while preserving line-wrapped phrases."""
    # Join line wraps with a single space so multi-line phrases like "Skimmed Milk\nPowder" stay intact.
    unwrapped = re.sub(r"-\s*\r?\n\s*", "", text or "")
    unwrapped = re.sub(r"\r?\n+", " ", unwrapped)

    parts: list[str] = []
    buf: list[str] = []
    for char in unwrapped:
        if char in ",;()[]{}":
            phrase = clean_phrase("".join(buf))
            if phrase and not re.fullmatch(r"ingredients?", phrase, re.I):
                if char in ")]}" and PERCENT_ONLY_RE.fullmatch(phrase) and parts:
                    parts[-1] += f" ({phrase})"
                else:
                    parts.append(phrase)
            buf = []
        else:
            buf.append(char)
    phrase = clean_phrase("".join(buf))
    if phrase and not re.fullmatch(r"ingredients?", phrase, re.I):
        parts.append(phrase)
    return parts


def _split_statement_body(text: str) -> list[str]:
    base = segment(text)
    if not base:
        return []
    return _split_balanced(text)


def extract_mentions(raw_text: str) -> list[tuple[str, bool, bool]]:
    """Return (observed_phrase, is_precautionary, in_additive_context) tuples."""
    if not raw_text or not raw_text.strip():
        return []
    text = raw_text
    stop = STOP_RE.search(text)
    if stop:
        text = text[:stop.start()]

    declarations: list[tuple[str, bool]] = []

    # 1. Extract precautionary statements safely with while-search so offsets never go stale.
    while True:
        match = PRECAUTION_RE.search(text)
        if not match:
            break
        next_match = re.search(
            r"\b(?:contains\s*:|may\s+contain|traces?\s+of|processed\s+in\s+a\s+facility)\b",
            text[match.end():],
            re.I,
        )
        end = match.end() + next_match.start() if next_match else len(text)
        body = text[match.end():end]
        declarations.extend((part, True) for part in _split_statement_body(body))
        text = text[:match.start()] + " " + text[end:]

    # 2. Extract explicit Contains: declarations (is_precautionary=False) safely.
    while True:
        match = CONTAINS_RE.search(text)
        if not match:
            break
        next_match = CONTAINS_RE.search(text[match.end():])
        end = match.end() + next_match.start() if next_match else len(text)
        body = text[match.end():end]
        declarations.extend((part, False) for part in _split_statement_body(body))
        text = text[:match.start()] + " " + text[end:]

    # 3. Main ingredient body using production segment() heading/stop rules.
    main_segments = segment(text)
    all_parts: list[tuple[str, bool]] = []
    if main_segments:
        main = text
        heading = INGREDIENT_HEAD_RE.search(main)
        if heading:
            main = main[heading.end():]
        stop = STOP_RE.search(main)
        if stop:
            main = main[:stop.start()]
        all_parts.extend((part, False) for part in _split_statement_body(main))
    all_parts.extend(declarations)

    # 4. Track additive functional-header context for bare INS codes like (322) or (500, 503).
    enriched: list[tuple[str, bool, bool]] = []
    additive_ctx_remaining = 0
    for phrase, flag in all_parts:
        cleaned = clean_phrase(phrase)
        if not cleaned:
            continue
        norm = normalize(cleaned)
        if FUNCTIONAL_HEADER_RE.fullmatch(norm):
            additive_ctx_remaining = 4
            enriched.append((cleaned, flag, True))
        elif CODE_RE.search(cleaned):
            additive_ctx_remaining = max(additive_ctx_remaining - 1, 2)
            enriched.append((cleaned, flag, True))
        elif BARE_CODE_RE.fullmatch(norm) and additive_ctx_remaining > 0:
            enriched.append((cleaned, flag, True))
            additive_ctx_remaining -= 1
        else:
            additive_ctx_remaining = max(0, additive_ctx_remaining - 1)
            enriched.append((cleaned, flag, False))
    return enriched


def is_noise(text: str, in_additive_context: bool = False, bare_code_map: dict[str, set[str]] | None = None) -> bool:
    value = clean_phrase(text)
    if not value or PERCENT_ONLY_RE.fullmatch(value):
        return True
    if CODE_RE.search(value):
        return False
    norm = normalize(value)
    if bare_code_map and BARE_CODE_RE.fullmatch(norm) and norm in bare_code_map:
        return False
    letters = [char for char in value if char.isalpha()]
    if len(letters) < 2:
        return True
    if len(letters) <= 2 and len(set(char.casefold() for char in letters)) == 1:
        return True
    if re.fullmatch(r"\s*[.!?*#]+\s*[A-Za-z]{1,2}\s*", text or ""):
        return True
    return False


def load_vocabulary(entity_rows: list[dict[str, str]], crosswalk_rows: list[dict[str, str]]):
    cross_by_slug = {r["database_slug"]: r["fl_class_id"] for r in crosswalk_rows if r.get("database_slug")}
    entities: list[dict[str, Any]] = []
    seed_terms: dict[str, set[str]] = defaultdict(set)
    bare_code_map: dict[str, set[str]] = defaultdict(set)
    proposed_terms: dict[str, tuple[str, str]] = {}

    for row in entity_rows:
        is_seed = row.get("in_db_seed", "").casefold() == "true"
        slug = row["slug"]
        names = {row.get("canonical_name", ""), slug.replace("_", " "), *json_list(row.get("aliases", ""))}
        e_number = row.get("e_number", "").strip()
        if is_seed:
            entity = {
                "slug": slug,
                "canonical_name": row.get("canonical_name", ""),
                "entity_type": row.get("entity_type", "unknown"),
                "e_number": e_number,
                "fl_class_id": cross_by_slug.get(slug, ""),
                "ocr_frequency": row.get("ocr_frequency", "0"),
            }
            entities.append(entity)
            for name in names:
                key = normalize(name)
                if key:
                    seed_terms[key].add(slug)
            if e_number:
                code = e_number.upper().replace(" ", "")
                num = re.sub(r"^E", "", code)
                for term in (code, f"E{num}", f"INS{num}", f"INS {num}"):
                    seed_terms[normalize(term)].add(slug)
                bare_code_map[num.casefold()].add(slug)
        else:
            proposed = slug.removeprefix("PROPOSED::")
            for name in names:
                key = normalize(name)
                if key:
                    proposed_terms[key] = (proposed, row.get("ocr_frequency", "0"))
    return entities, seed_terms, bare_code_map, proposed_terms


def _plural_candidates(key: str) -> list[str]:
    candidates = []
    if len(key) > 4 and key.endswith("ies"):
        candidates.append(key[:-3] + "y")
    if len(key) > 3 and key.endswith("es"):
        candidates.append(key[:-2])
    if len(key) > 3 and key.endswith("s"):
        candidates.append(key[:-1])
    return candidates


def suggest(
    text: str,
    entities: list[dict[str, Any]],
    seed_terms: dict[str, set[str]],
    bare_code_map: dict[str, set[str]],
    proposed_terms: dict[str, tuple[str, str]],
    in_additive_context: bool = False,
):
    key = normalize(text)
    match = {
        "label": "", "fl_class_id": "", "entity_type": "unknown",
        "tier": "unmatched", "score": "", "proposed_slug": "",
        "ocr_frequency": "", "status": "ambiguous", "notes": "",
    }
    if FUNCTIONAL_HEADER_RE.fullmatch(key):
        match.update(
            tier="functional_header",
            status="rejected",
            notes="Additive functional header or boilerplate, not an ingredient entity; verify before rejecting.",
        )
        return match

    # Bare INS/E number code (e.g. "322", "500", "503")
    if BARE_CODE_RE.fullmatch(key) and key in bare_code_map:
        slugs = bare_code_map[key]
        if len(slugs) == 1:
            slug = next(iter(slugs))
            ent = next(e for e in entities if e["slug"] == slug)
            tier = "e_ins_code" if in_additive_context else "fuzzy_suggestion"
            note = (
                "Bare INS/E number in additive context; verify against image."
                if in_additive_context
                else "Standalone 3-4 digit number matches seed E-number; verify additive context on image."
            )
            match.update(
                label=slug, fl_class_id=ent["fl_class_id"], entity_type=ent["entity_type"],
                tier=tier, score="0.950" if not in_additive_context else "1.000",
                status="pending_review", notes=note,
            )
            return match

    if is_noise(text, in_additive_context, bare_code_map):
        match.update(tier="rejected_noise", status="rejected", notes="Likely non-ingredient or garbled OCR; check image before confirming rejection.")
        return match

    slugs = seed_terms.get(key, set())
    if len(slugs) == 1:
        slug = next(iter(slugs))
        ent = next(e for e in entities if e["slug"] == slug)
        tier = "e_ins_code" if CODE_RE.search(text) else "exact_db"
        match.update(label=slug, fl_class_id=ent["fl_class_id"], entity_type=ent["entity_type"], tier=tier, score="1.000", status="pending_review")
        return match
    if len(slugs) > 1:
        match.update(tier="ambiguous", notes="Exact surface form maps to multiple seeded entities; manual review required.")
        return match

    # Check plural -> singular exact DB match (e.g. "almonds" -> "almond")
    for singular in _plural_candidates(key):
        s_slugs = seed_terms.get(singular, set())
        if len(s_slugs) == 1:
            slug = next(iter(s_slugs))
            ent = next(e for e in entities if e["slug"] == slug)
            match.update(
                label=slug, fl_class_id=ent["fl_class_id"], entity_type=ent["entity_type"],
                tier="fuzzy_suggestion", score="0.950", status="pending_review",
                notes=f"Plural/inflected match to seeded term '{singular}'; verify before approval.",
            )
            return match

    if key in proposed_terms:
        proposed, frequency = proposed_terms[key]
        match.update(tier="proposed_only", proposed_slug=proposed, ocr_frequency=frequency, notes=f"Proposed taxonomy gap; OCR frequency in entity list: {frequency}. Not an active label.")
        return match

    # Conservative fuzzy matching allowing Tesseract I/l confusion on first char.
    tolerance = max(2, round(len(key) * 0.18))
    first_chars = {key[0]} if key else set()
    if key and key[0] == "l":
        first_chars.add("i")
    elif key and key[0] == "i":
        first_chars.add("l")
    if len(key) > 2:
        first_chars.add(key[1])

    candidate_terms = [
        term for term in seed_terms
        if len(term) >= 5
        and abs(len(term) - len(key)) <= tolerance
        and term[0] in first_chars
    ]
    scored = sorted(((difflib.SequenceMatcher(None, key, term, autojunk=False).ratio(), term) for term in candidate_terms), reverse=True)
    if scored and scored[0][0] >= 0.84 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.04):
        best_score, best_term = scored[0]
        best_slugs = seed_terms[best_term]
        if len(best_slugs) == 1:
            slug = next(iter(best_slugs))
            ent = next(e for e in entities if e["slug"] == slug)
            match.update(label=slug, fl_class_id=ent["fl_class_id"], entity_type=ent["entity_type"], tier="fuzzy_suggestion", score=f"{best_score:.3f}", status="pending_review", notes="Fuzzy OCR suggestion only; verify against image before approval.")
            return match
    return match


def build_outputs(raw_rows: list[dict[str, str]], entity_rows: list[dict[str, str]], crosswalk_rows: list[dict[str, str]]):
    entities, seed_terms, bare_code_map, proposed_terms = load_vocabulary(entity_rows, crosswalk_rows)
    mention_rows: list[dict[str, str]] = []
    phrase_groups: dict[tuple[str, bool], list[dict[str, str]]] = defaultdict(list)
    total_segments = 0

    for source in raw_rows:
        sample_id = Path(source.get("image_path", "")).stem
        raw = source.get("raw_ocr_text", "")
        for phrase, precautionary, in_additive_ctx in extract_mentions(raw):
            total_segments += 1
            suggestion = suggest(phrase, entities, seed_terms, bare_code_map, proposed_terms, in_additive_ctx)
            normalized = normalize(phrase)
            phrase_identity = normalized or "[noise] " + re.sub(r"\s+", " ", unicodedata.normalize("NFKC", phrase).casefold()).strip()
            phrase_key = phrase_identity + (" [precautionary]" if precautionary else "")
            row = {
                "sample_id": sample_id,
                "source_id": sample_id,  # group by capture so create_splits.py preserves train/val/test boundaries
                "coco_split": source.get("location", ""),
                "text": phrase,
                "normalized_text": normalized,
                "label": "",  # suggestions never become active annotation labels until reviewed
                "fl_class_id": "",
                "entity_type": "unknown",
                "is_precautionary": str(precautionary).lower(),
                "annotation_status": "pending_review" if suggestion["status"] != "rejected" else "rejected",
                "suggested_label": suggestion["label"],
                "suggested_fl_class_id": suggestion["fl_class_id"],
                "suggested_entity_type": suggestion["entity_type"],
                "match_tier": suggestion["tier"],
                "similarity_score": suggestion["score"],
                "proposed_slug": suggestion["proposed_slug"],
                "suggested_status": suggestion["status"],
                "ocr_frequency": suggestion["ocr_frequency"],
                "notes": suggestion["notes"],
                "rationale": "",
            }
            mention_rows.append(row)
            phrase_groups[(phrase_key, precautionary)].append({**row, "example_raw_ocr": raw})

    queue_rows: list[dict[str, str]] = []
    for (phrase_key, precautionary), rows in phrase_groups.items():
        # Prefer the most informative tier if identical phrase appeared both with/without additive context
        tier_priority = {"e_ins_code": 0, "exact_db": 1, "fuzzy_suggestion": 2, "proposed_only": 3, "ambiguous": 4, "functional_header": 5, "rejected_noise": 6, "unmatched": 7}
        best = min(rows, key=lambda r: tier_priority.get(r["match_tier"], 99))
        queue_rows.append({
            "phrase_key": phrase_key,
            "sample_text": best["text"],
            "occurrence_count": str(len(rows)),
            "suggested_label": best["suggested_label"],
            "suggested_fl_class_id": best["suggested_fl_class_id"],
            "suggested_entity_type": best["suggested_entity_type"],
            "is_precautionary": str(precautionary).lower(),
            "match_tier": best["match_tier"],
            "similarity_score": best["similarity_score"],
            "proposed_slug": best["proposed_slug"],
            "suggested_status": best["suggested_status"],
            "example_raw_ocr": best["example_raw_ocr"],
            "approved_label": "",
            "approved_entity_type": "",
            "approved_status": "",
            "reviewer": "",
            "notes": best["notes"],
            "rationale": "",
        })

    # Include ALL phrase groups (including exact_db and e_ins_code) so every mention can be reviewed and applied.
    queue_rows.sort(key=lambda row: (-int(row["occurrence_count"]), row["phrase_key"]))
    return mention_rows, queue_rows, total_segments, len(phrase_groups)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=RAW)
    parser.add_argument("--entities", type=Path, default=ENTITIES)
    parser.add_argument("--crosswalk", type=Path, default=CROSSWALK)
    parser.add_argument("--queue-out", type=Path, default=QUEUE_OUT)
    parser.add_argument("--mentions-out", type=Path, default=MENTIONS_OUT)
    parser.add_argument("--force", action="store_true", help="Replace the two generated review outputs")
    args = parser.parse_args()
    for output in (args.queue_out, args.mentions_out):
        if output.exists() and not args.force:
            raise FileExistsError(f"Refusing to overwrite existing review output: {output}")

    raw_rows = read_csv(args.input)
    entity_rows = read_csv(args.entities)
    crosswalk_rows = read_csv(args.crosswalk)
    mentions, queue, segments, all_phrase_contexts = build_outputs(raw_rows, entity_rows, crosswalk_rows)
    write_csv(args.queue_out, queue, QUEUE_FIELDS)
    write_csv(args.mentions_out, mentions, MENTION_FIELDS)

    tiers = Counter(row["match_tier"] for row in mentions)
    queue_tiers = Counter(row["match_tier"] for row in queue)
    print(json.dumps({
        "raw_captures_processed": len(raw_rows),
        "segments_extracted": segments,
        "total_mentions": len(mentions),
        "unique_phrase_contexts_in_queue": all_phrase_contexts,
        "mentions_by_match_tier": dict(sorted(tiers.items())),
        "queue_phrases_by_match_tier": dict(sorted(queue_tiers.items())),
        "review_queue": str(args.queue_out.relative_to(ROOT) if args.queue_out.is_relative_to(ROOT) else args.queue_out),
        "mentions_file": str(args.mentions_out.relative_to(ROOT) if args.mentions_out.is_relative_to(ROOT) else args.mentions_out),
        "top_20_unmatched_or_proposed": [
            {"phrase": row["sample_text"], "count": int(row["occurrence_count"]), "tier": row["match_tier"], "proposed_slug": row["proposed_slug"]}
            for row in queue if row["match_tier"] in {"unmatched", "proposed_only"}
        ][:20],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
