"""Build the seed-aligned entity list, OCR coverage audit, and annotation guide."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from ml.data.v4.taxonomy import TAXONOMY
from ml.inference import segment

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
SEED = ROOT / "knowledge_base_seed"
CROSSWALK = DATA / "annotated" / "fl_to_slug_crosswalk.csv"
RAW = DATA / "raw" / "ocr_samples.csv"
ANNOTATIONS = DATA / "annotated" / "ocr_ingredients.csv"
ENTITIES_OUT = DATA / "entities.csv"
AUDIT_OUT = DATA / "entity_coverage_audit.json"
GUIDE_OUT = DATA / "ANNOTATION_GUIDELINES.md"
SEED_FILES = (
    "seed_ingredients.sql",
    "seed_additives.sql",
    "seed_mappings.sql",
    "seed_allergens.sql",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def strip_sql_comments(text: str) -> str:
    output: list[str] = []
    quote = False
    i = 0
    while i < len(text):
        if quote:
            output.append(text[i])
            if text[i] == "'":
                if i + 1 < len(text) and text[i + 1] == "'":
                    output.append(text[i + 1])
                    i += 2
                    continue
                quote = False
            i += 1
            continue
        if text[i] == "'":
            quote = True
            output.append(text[i])
            i += 1
        elif text.startswith("--", i):
            end = text.find("\n", i)
            if end < 0:
                break
            output.append("\n")
            i = end + 1
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                raise ValueError("Unterminated SQL block comment")
            output.append(" ")
            i = end + 2
        else:
            output.append(text[i])
            i += 1
    return "".join(output)


def decode_sql_field(raw: str) -> str:
    raw = raw.strip()
    match = re.fullmatch(r"'((?:''|[^'])*)'(?:\s*::[\w.]+)?", raw, re.S)
    if match:
        return match.group(1).replace("''", "'")
    raw = re.sub(r"\s*::[\w.]+\s*$", "", raw)
    return "" if raw.upper() == "NULL" else raw


def split_sql_fields(body: str) -> list[str]:
    fields: list[str] = []
    quote = False
    depth = 0
    start = 0
    i = 0
    while i < len(body):
        char = body[i]
        if quote:
            if char == "'":
                if i + 1 < len(body) and body[i + 1] == "'":
                    i += 2
                    continue
                quote = False
        elif char == "'":
            quote = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            fields.append(decode_sql_field(body[start:i]))
            start = i + 1
        i += 1
    fields.append(decode_sql_field(body[start:]))
    return fields


def sql_values(sql: str, anchor: str, stop_pattern: str) -> list[list[str]]:
    start_anchor = sql.lower().index(anchor.lower())
    values_match = re.search(r"\bVALUES\b", sql[start_anchor:], re.I)
    if not values_match:
        raise ValueError(f"VALUES not found after {anchor}")
    start = start_anchor + values_match.end()
    stop = re.search(stop_pattern, sql[start:], re.I | re.S)
    block = strip_sql_comments(sql[start:start + stop.start()] if stop else sql[start:])
    rows: list[list[str]] = []
    depth = 0
    quote = False
    row_start: int | None = None
    i = 0
    while i < len(block):
        char = block[i]
        if quote:
            if char == "'":
                if i + 1 < len(block) and block[i + 1] == "'":
                    i += 2
                    continue
                quote = False
        elif char == "'":
            quote = True
        elif char == "(":
            if depth == 0:
                row_start = i + 1
            depth += 1
        elif char == ")":
            # A subquery/CTE's closing parenthesis follows its final VALUES tuple.
            if depth == 0:
                break
            depth -= 1
            if depth == 0 and row_start is not None:
                rows.append(split_sql_fields(block[row_start:i]))
                row_start = None
        i += 1
    if depth or quote:
        raise ValueError(f"Unclosed SQL tuple after {anchor}")
    return rows


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", str(value or "")).casefold().replace("_", " ")
    return " ".join(re.sub(r"[^\w]+", " ", value, flags=re.UNICODE).split())


def phrase_pattern(term: str) -> re.Pattern[str] | None:
    tokens = normalize(term).split()
    if not tokens:
        return None
    return re.compile(r"(?<!\w)" + r"[\W_]+".join(map(re.escape, tokens)) + r"(?!\w)", re.I)


def e_number_pattern(code: str) -> re.Pattern[str] | None:
    match = re.fullmatch(r"E\s*[- ]?\s*(\d{3,4}[a-z]?)", str(code or "").strip(), re.I)
    if not match:
        return None
    number = match.group(1)
    return re.compile(r"(?<![a-z0-9])(?:e|ins)\s*[-:]?\s*" + re.escape(number) + r"(?![a-z0-9])", re.I)


def build() -> dict[str, object]:
    required = (CROSSWALK, RAW, ANNOTATIONS, *(SEED / name for name in SEED_FILES))
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    for path in (ENTITIES_OUT, AUDIT_OUT, GUIDE_OUT):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite existing output: {path}")

    sql = {name: (SEED / name).read_text(encoding="utf-8-sig") for name in SEED_FILES}
    core = sql_values(sql["seed_ingredients.sql"], "INSERT INTO kb.ingredients", "ON CONFLICT")
    aliases = sql_values(sql["seed_ingredients.sql"], "INSERT INTO kb.ingredient_aliases", r"\)\s+AS a\s*\(")
    additives = sql_values(sql["seed_additives.sql"], "WITH raw_additives", r"\),\s*inserted_ingredients\s+AS")
    allergen_mappings = sql_values(sql["seed_mappings.sql"], "WITH mapping_data", r"\)\s*INSERT INTO kb\.ingredient_allergens")
    allergen_groups = sql_values(sql["seed_allergens.sql"], "INSERT INTO kb.allergen_groups", "ON CONFLICT")
    additive_categories = sql_values(sql["seed_allergens.sql"], "INSERT INTO kb.additive_categories", "ON CONFLICT")
    if any(len(row) < 4 for row in core) or any(len(row) < 6 for row in additives) or any(len(row) < 5 for row in allergen_mappings):
        raise ValueError("Unexpected SQL seed tuple schema")

    entities: dict[str, dict[str, object]] = {}
    for row in core:
        slug, canonical, ingredient_type = row[:3]
        if slug in entities:
            raise ValueError(f"Duplicate core seed slug: {slug}")
        entities[slug] = {
            "slug": slug, "canonical_name": canonical, "ingredient_type": ingredient_type,
            "aliases": [], "e_number": "", "additive_category": "", "concern_level": "",
            "allergen_certainty": {},
        }
    for row in aliases:
        if len(row) >= 2 and row[0] in entities:
            entities[row[0]]["aliases"].append(row[1])
    for row in additives:
        slug, canonical, e_number, category, concern = row[:5]
        entry = entities.setdefault(slug, {
            "slug": slug, "canonical_name": canonical, "ingredient_type": "additive",
            "aliases": [], "allergen_certainty": {},
        })
        if entry.get("canonical_name") and entry["canonical_name"] != canonical:
            raise ValueError(f"Conflicting canonical names for seed slug {slug}")
        entry.update(canonical_name=canonical, ingredient_type="additive", e_number=e_number,
                     additive_category=category, concern_level=concern)
    for row in allergen_mappings:
        slug, allergen_code, certainty = row[:3]
        if slug in entities:
            entities[slug]["allergen_certainty"][allergen_code] = certainty
    allergen_names = {row[0]: row[1] for row in allergen_groups if len(row) >= 2}
    for entry in entities.values():
        entry["aliases"] = sorted(set(a.strip() for a in entry["aliases"] if a.strip()), key=str.casefold)
        entry["allergen_groups"] = sorted(entry["allergen_certainty"])

    with RAW.open(encoding="utf-8-sig", newline="") as stream:
        raw_rows = list(csv.DictReader(stream))
    if not raw_rows or not {"image_path", "raw_ocr_text"}.issubset(raw_rows[0]):
        raise ValueError("OCR source schema is invalid or empty")
    segmented = [segment(row.get("raw_ocr_text", "")) for row in raw_rows]

    entity_frequency: dict[str, int] = {}
    entity_occurrences: dict[str, int] = {}
    entity_term_counts: dict[str, dict[str, int]] = {}
    owners: dict[str, set[str]] = defaultdict(set)
    for slug, entity in entities.items():
        terms = sorted(set([entity["canonical_name"], slug, *entity["aliases"]]), key=str.casefold)
        compiled = [(term, phrase_pattern(term)) for term in terms]
        compiled = [(term, pattern) for term, pattern in compiled if pattern]
        for term, _ in compiled:
            owners[normalize(term)].add(slug)
        e_pattern = e_number_pattern(entity.get("e_number", ""))
        row_count = occurrence_count = 0
        term_counts: Counter[str] = Counter()
        for segments in segmented:
            row_hit = False
            for text in segments:
                text = unicodedata.normalize("NFKC", text)
                for term, pattern in compiled:
                    matches = list(pattern.finditer(text))
                    if matches:
                        row_hit = True
                        occurrence_count += len(matches)
                        term_counts[term] += len(matches)
                if e_pattern:
                    matches = list(e_pattern.finditer(text))
                    if matches:
                        row_hit = True
                        occurrence_count += len(matches)
                        term_counts[f"E/INS {entity['e_number']}"] += len(matches)
            row_count += int(row_hit)
        entity_frequency[slug] = row_count
        entity_occurrences[slug] = occurrence_count
        entity_term_counts[slug] = dict(term_counts)

    with CROSSWALK.open(encoding="utf-8-sig", newline="") as stream:
        old_crosswalk = list(csv.DictReader(stream))
    taxonomy = {entry.class_id: entry for entry in TAXONOMY}
    if len(taxonomy) != len(TAXONOMY) or len(old_crosswalk) != len(TAXONOMY):
        raise ValueError("Taxonomy and crosswalk row counts do not reconcile")
    if len({row.get("fl_class_id", "") for row in old_crosswalk}) != len(old_crosswalk):
        raise ValueError("Duplicate FL IDs in crosswalk")

    by_term: dict[str, set[str]] = defaultdict(set)
    for slug, entity in entities.items():
        for term in [entity["canonical_name"], slug, *entity["aliases"]]:
            if normalize(term):
                by_term[normalize(term)].add(slug)

    aligned: list[dict[str, str]] = []
    class_frequency: dict[str, int] = {}
    resolved_classes: dict[str, list[str]] = defaultdict(list)
    remaps: list[dict[str, str]] = []
    unresolved: list[dict[str, str]] = []
    for old in old_crosswalk:
        class_id = old["fl_class_id"]
        if class_id not in taxonomy:
            raise ValueError(f"Unknown FL class ID {class_id}")
        taxon = taxonomy[class_id]
        terms = {taxon.canonical_name, *taxon.aliases}
        patterns = [phrase_pattern(term) for term in terms]
        patterns = [pattern for pattern in patterns if pattern]
        freq = sum(any(pattern.search(unicodedata.normalize("NFKC", text)) for pattern in patterns for text in segments)
                   for segments in segmented)
        class_frequency[class_id] = freq
        matches: set[str] = set()
        for term in terms:
            matches.update(by_term.get(normalize(term), set()))
        old_slug = old["database_slug"].strip()
        proposed = ""
        if len(matches) == 1:
            slug = next(iter(matches))
            status, recommendation = "matched_seed_exact_or_explicit_alias", "use_seed_entity"
            resolved_classes[slug].append(class_id)
            if slug != old_slug:
                remaps.append({"fl_class_id": class_id, "canonical_name": taxon.canonical_name,
                               "old_slug": old_slug, "new_slug": slug})
        else:
            slug = ""
            proposed = re.sub(r"[^a-z0-9]+", "_", normalize(taxon.canonical_name)).strip("_") or f"fl_{class_id.lower()}"
            if proposed in entities:
                proposed = "proposed_" + proposed
            if len(matches) > 1:
                status, recommendation = "ambiguous_seed_alias_collision", "human_resolve_before_annotation"
            elif old_slug not in entities:
                status = "missing_seed_entity"
                recommendation = "review_seed_addition" if freq else "defer_or_drop_unobserved"
            else:
                status = "existing_slug_semantic_conflict"
                recommendation = "review_seed_mapping_or_add_entity" if freq else "defer_or_drop_unobserved"
            unresolved.append({"fl_class_id": class_id, "canonical_name": taxon.canonical_name,
                               "old_slug": old_slug, "proposed_slug": proposed,
                               "mapping_status": status, "ocr_frequency": str(freq),
                               "recommendation": recommendation})
        aligned.append({
            "fl_class_id": class_id, "database_slug": slug,
            "canonical_name": taxon.canonical_name, "type": taxon.type,
            "category": taxon.category, "proposed_slug": proposed,
            "mapping_status": status, "ocr_frequency": str(freq),
            "recommendation": recommendation, "_old_slug": old_slug,
        })

    proposals = []
    for row in aligned:
        if row["database_slug"]:
            continue
        taxon = taxonomy[row["fl_class_id"]]
        proposal = next(item for item in unresolved if item["fl_class_id"] == row["fl_class_id"])
        proposals.append({
            "slug": f"PROPOSED::{row['proposed_slug']}",
            "canonical_name": taxon.canonical_name,
            "entity_type": "additive" if taxon.type == "additive" else "ingredient",
            "ingredient_type": "additive" if taxon.type == "additive" else "",
            "e_number": "", "additive_category": "", "concern_level": "",
            "allergen_groups": "[]", "allergen_certainty": "{}", "aliases": "[]",
            "ocr_frequency": row["ocr_frequency"], "in_db_seed": "false",
            "taxonomy_class_ids": json.dumps([row["fl_class_id"]]),
            "mapping_status": row["mapping_status"], "recommendation": row["recommendation"],
        })

    entity_fields = ["slug", "canonical_name", "entity_type", "ingredient_type", "e_number",
                     "additive_category", "concern_level", "allergen_groups", "allergen_certainty",
                     "aliases", "ocr_frequency", "in_db_seed", "taxonomy_class_ids",
                     "mapping_status", "recommendation"]
    entity_rows = []
    for slug, entity in entities.items():
        entity_rows.append({
            "slug": slug, "canonical_name": entity["canonical_name"],
            "entity_type": "additive" if entity["ingredient_type"] == "additive" else "ingredient",
            "ingredient_type": entity["ingredient_type"], "e_number": entity.get("e_number", ""),
            "additive_category": entity.get("additive_category", ""),
            "concern_level": entity.get("concern_level", ""),
            "allergen_groups": json.dumps(entity["allergen_groups"], ensure_ascii=False),
            "allergen_certainty": json.dumps(entity["allergen_certainty"], sort_keys=True, ensure_ascii=False),
            "aliases": json.dumps(entity["aliases"], ensure_ascii=False),
            "ocr_frequency": entity_frequency[slug], "in_db_seed": "true",
            "taxonomy_class_ids": json.dumps(sorted(resolved_classes.get(slug, []))),
            "mapping_status": "seed_authoritative", "recommendation": "retain_seed_entity",
        })
    entity_rows.extend(proposals)
    entity_rows.sort(key=lambda row: (row["in_db_seed"] != "true", row["entity_type"], row["slug"]))

    ambiguous_surface_forms = {
        term: sorted(slugs) for term, slugs in sorted(owners.items()) if len(slugs) > 1
    }
    missing_seed_slugs = [row for row in unresolved if row["mapping_status"] == "missing_seed_entity"]
    existing_conflicts = [row for row in unresolved if row["mapping_status"] == "existing_slug_semantic_conflict"]
    missing_after_remaps = [row for row in aligned if row["_old_slug"] not in entities and not row["database_slug"]]
    core_slugs = {row[0] for row in core}
    additive_slugs = {row[0] for row in additives}
    distinct_e_hits = sum(sum(count for term, count in entity_term_counts[slug].items() if term.startswith("E/INS "))
                          for slug in entities)
    seed_hashes = {name: sha256(SEED / name) for name in SEED_FILES}
    protected_hashes = {"raw": sha256(RAW), "annotations": sha256(ANNOTATIONS)}
    crosswalk_before_hash = sha256(CROSSWALK)

    report = {
        "title": "FoodLence canonical entity coverage and crosswalk audit",
        "source_files": {
            "raw_ocr_samples": {"path": "ml/data/raw/ocr_samples.csv", "sha256": protected_hashes["raw"], "rows": len(raw_rows)},
            "annotation_csv_sha256_before_and_after": protected_hashes["annotations"],
            "seed_sql_sha256": seed_hashes,
            "crosswalk_sha256_before": crosswalk_before_hash,
        },
        "method": {
            "segmenter": "ml.inference.segment (production implementation)",
            "text_matching": "NFKC/casefold, underscore and punctuation normalization, exact token-boundary phrase matches",
            "additive_codes": "Seed E-numbers matched as E### or INS ### with optional spacing/hyphen",
            "frequency_definition": "Distinct OCR capture rows with a match; literal segment occurrences are counted separately.",
            "crosswalk_rule": "Only exact taxonomy canonical-name/alias matches to seed canonical names, slug spellings, or explicit SQL aliases are activated.",
        },
        "seed_counts": {
            "core_ingredient_rows": len(core), "unique_core_slugs": len(core_slugs),
            "curated_alias_rows": len(aliases), "unique_alias_entities": len({row[0] for row in aliases}),
            "additive_rows": len(additives), "unique_additive_slugs": len(additive_slugs),
            "distinct_seed_entity_slugs": len(entities), "allergen_mapping_rows": len(allergen_mappings),
            "allergen_groups": len(allergen_groups), "additive_categories": len(additive_categories),
            "entity_types": dict(Counter(entity["ingredient_type"] for entity in entities.values())),
            "seed_additives_with_e_number": sum(bool(entity.get("e_number")) for entity in entities.values()),
        },
        "ocr_counts": {
            "capture_rows": len(raw_rows), "nonempty_ocr_rows": sum(bool(row.get("raw_ocr_text", "").strip()) for row in raw_rows),
            "empty_ocr_rows": sum(not row.get("raw_ocr_text", "").strip() for row in raw_rows),
            "segments_from_production_segmenter": sum(map(len, segmented)),
            "seed_entities_seen": sum(value > 0 for value in entity_frequency.values()),
            "e_or_ins_code_occurrences": distinct_e_hits,
            "ambiguous_seed_surface_forms": len(ambiguous_surface_forms),
        },
        "crosswalk_alignment": {
            "taxonomy_class_count": len(TAXONOMY), "input_crosswalk_rows": len(old_crosswalk),
            "safe_seed_mappings": sum(bool(row["database_slug"]) for row in aligned),
            "corrected_slug_mappings": len(remaps),
            "missing_slug_classes_after_32_known_prefix_repairs": len(missing_after_remaps),
            "seed_slug_present_but_semantic_conflict": len(existing_conflicts),
            "unresolved_class_count": len(unresolved),
            "ambiguous_alias_collision_classes": sum(row["mapping_status"] == "ambiguous_seed_alias_collision" for row in unresolved),
            "expected_71_missing_slugs_confirmed": len(missing_after_remaps) == 71,
            "original_crosswalk_slugs_absent_from_seed": sum(row.get("database_slug", "") not in entities for row in old_crosswalk),
            "corrected_mappings_from_absent_slugs": sum(row["old_slug"] not in entities for row in remaps),
            "corrected_mappings_replacing_existing_semantic_conflicts": sum(row["old_slug"] in entities for row in remaps),
            "reconciliation_note": (
                "The source crosswalk had 103 slugs absent from the seed. Of 32 corrections, 31 replaced absent slugs; "
                "FL-141 replaced the present but semantically incompatible citric_acid_anhydrous with e330_citric_acid. "
                "Therefore 72 missing-slug classes remain (103 - 31), rather than the brief's expected 71."
            ),
        },
        "seed_reference_taxonomies": {
            "allergen_groups": [{"code": row[0], "name": row[1]} for row in allergen_groups if len(row) >= 2],
            "additive_categories": [{"code": row[0], "name": row[1]} for row in additive_categories if len(row) >= 2],
            "unmatched_allergen_mapping_rows": sum(row[0] not in entities for row in allergen_mappings if row),
        },
        "corrected_crosswalk_mappings": remaps,
        "missing_seed_slug_classes": missing_seed_slugs,
        "existing_slug_semantic_conflicts": existing_conflicts,
        "ambiguous_surface_forms": ambiguous_surface_forms,
        "entity_frequency": [
            {
                "slug": slug, "canonical_name": entity["canonical_name"],
                "entity_type": "additive" if entity["ingredient_type"] == "additive" else "ingredient",
                "ingredient_type": entity["ingredient_type"], "e_number": entity.get("e_number", ""),
                "additive_category": entity.get("additive_category", ""),
                "concern_level": entity.get("concern_level", ""),
                "allergen_mappings": [
                    {"allergen_code": code, "allergen_group_name": allergen_names.get(code, ""), "certainty": certainty}
                    for code, certainty in sorted(entity["allergen_certainty"].items())
                ],
                "ocr_frequency": entity_frequency[slug], "segment_occurrences": entity_occurrences[slug],
                "matched_terms": entity_term_counts[slug],
            }
            for slug, entity in sorted(entities.items())
        ],
        "limitations": [
            "OCR frequency is literal text evidence, not a human label or proof of ingredient identity.",
            "Source image paths are local absolute paths; source image files are not copied into the deliverables.",
            "Unresolved crosswalk classes are not safe annotation labels until Deemantha approves a mapping or seed addition.",
            "Ambiguous surface terms can match more than one seeded entity and are reported rather than treated as unique labels.",
            "segment() does not distinguish Contains from May contain; annotators must apply the explicit flag rules in ANNOTATION_GUIDELINES.md.",
        ],
    }

    guide = """# FoodLence OCR Annotation Guidelines

## Frozen entity contract

`ml/data/entities.csv` is the annotation vocabulary for this sprint. For rows with `in_db_seed=true`, `slug` must exactly equal `kb.ingredients.slug` from the seed SQL. Use that exact value as `label`; never use a display name, FL ID, E-number, or guessed synonym as the label.

Rows with `in_db_seed=false` use a `PROPOSED::` prefix and are proposals only. Do not use them as active labels until Deemantha approves the entity and adds it to the seed. The aligned crosswalk leaves `database_slug` blank for unresolved classes and records the proposal and reason.

Seed canonical names, ingredient types, curated aliases, additive E-number/category/concern metadata, and allergen code/certainty mappings are copied from the SQL seed files. `allergen_groups` lists seed codes; `allergen_certainty` preserves each code's certainty. These mappings do not establish that a particular product contains an allergen or is safe.

## Reviewing and segmenting OCR

1. Open the image in `image_path` and compare it with the untouched `raw_ocr_text`. Do not replace the source OCR value.
2. Use `segment()` in `ml/inference.py` as the starting point. It starts after an `Ingredients:` heading when present, stops at recognized nutrition/storage/manufacturer headings, converts line breaks to separators, and splits on commas, semicolons, and parentheses. It does not decide whether a phrase is an ingredient, parse percentages, or distinguish precautionary statements.
3. Check the segments against the image. Drop quantities and standalone percentages such as `55%` from labels, while preserving the ingredient phrase. Parentheses can contain a compound ingredient or sub-ingredients; annotate explicit listed components separately when they are visible. Do not infer undisclosed components.
4. `Contains:` is an explicit presence declaration and uses `is_precautionary=false`. `May contain`, `may contain traces of`, `traces of`, and facility-handling statements are precautionary and use `is_precautionary=true`. Keep these separate from the main ingredient list. `segment()` does not apply this distinction; the annotator must.

## Annotation fields

- `sample_id`: stable link to the OCR capture; use the agreed identifier for its `image_path` consistently.
- `source_id`: common product/package group ID for multiple captures of the same product. Do not invent relationships; leave blank pending identification if unknown.
- `text`: exact OCR phrase for one ingredient/additive mention, including OCR noise. This is the model input.
- `label`: exact approved `kb.ingredients.slug`; leave blank while unresolved.
- `fl_class_id`: fill only when the aligned crosswalk has an approved mapping; this is not the model label.
- `entity_type`: `ingredient`, `additive`, or `unknown` when classification is not possible.
- `is_precautionary`: true only for explicit precautionary wording; a `Contains:` declaration is not precautionary.
- `annotation_status`: `reviewed` only after a human checks image, text, and slug; `ambiguous` for uncertain OCR/mapping or a missing class; `rejected` for non-ingredient text or false OCR detections. Automated matching never constitutes human review.
- `notes`: concise transcription correction, context, uncertainty, or follow-up. Keep the raw OCR in the source file.
- `rationale`: explain visible-text and exact canonical/curated-alias/crosswalk evidence. Do not write a rationale for a guessed mapping.

## Edge cases

- **E-numbers and INS codes:** map only through an exact seed `e_number`; accept E### and INS ### spelling/spacing variants for the same code. Retain the observed OCR form in `text` and use the approved additive slug in `label`. If printed number and name disagree, mark `ambiguous` and record both.
- **Compound ingredients:** annotate the visible phrase and explicit named sub-ingredients. Never map a mixture to a chemically related but distinct entity.
- **OCR typos:** retain the noisy phrase in `text`; note a visually confirmed reading. Label only when the image makes the entity clear; otherwise mark `ambiguous`.
- **Local aliases:** use only aliases explicitly present in the seed. Seed examples include `Maida` and `Atta` for wheat flour, `Til` for sesame seed, `Dahi` for curd, `Kaju` for cashew, and `Pol Kiri` for coconut milk. Confirm context; do not invent translations.
- **Unknown or missing phrases:** use `entity_type=unknown`, blank `label`/`fl_class_id`, and `annotation_status=ambiguous` if it may be a real entity but has no approved mapping. Recommend a seed addition in notes. Never use `PROPOSED::` as a training label. Use `rejected` for text that is not an ingredient/additive.
- **Allergen statements:** annotate explicit `Contains:` presence separately from `May contain` precautionary text. Missing allergen text does not mean allergen-free, and seed mappings do not prove a product contains a particular allergen.

## Review discipline

Work from the image, one mention per annotation row. Keep automatic suggestions separate from reviewed labels. Use the actual reviewer's identity and a concise rationale. Reuse one `source_id` for images of the same package so future splits can keep them together.
"""

    # Write only the requested outputs and the permitted aligned crosswalk.
    with ENTITIES_OUT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=entity_fields)
        writer.writeheader()
        writer.writerows(entity_rows)

    crosswalk_fields = ["fl_class_id", "database_slug", "canonical_name", "type", "category",
                        "proposed_slug", "mapping_status", "ocr_frequency", "recommendation"]
    crosswalk_rows = [{field: row[field] for field in crosswalk_fields} for row in aligned]
    temp_path = CROSSWALK.with_suffix(".csv.tmp")
    with temp_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=crosswalk_fields)
        writer.writeheader()
        writer.writerows(crosswalk_rows)
    os.replace(temp_path, CROSSWALK)
    GUIDE_OUT.write_text(guide, encoding="utf-8")

    # Validate output counts and protect source annotations and seed inputs.
    with ENTITIES_OUT.open(encoding="utf-8-sig", newline="") as stream:
        written_entities = list(csv.DictReader(stream))
    with CROSSWALK.open(encoding="utf-8-sig", newline="") as stream:
        written_crosswalk = list(csv.DictReader(stream))
    seed_slugs = set(entities)
    if len(written_entities) != len(entity_rows) or len(written_crosswalk) != len(TAXONOMY):
        raise AssertionError("Generated entity/crosswalk row counts do not reconcile")
    if any(row["database_slug"] and row["database_slug"] not in seed_slugs for row in written_crosswalk):
        raise AssertionError("Aligned crosswalk references a non-seed slug")
    if any(row["in_db_seed"] == "true" and row["slug"] not in seed_slugs for row in written_entities):
        raise AssertionError("Entity seed flag does not match SQL seed slugs")
    if any(row["in_db_seed"] == "false" and not row["slug"].startswith("PROPOSED::") for row in written_entities):
        raise AssertionError("Proposed entity is not explicitly flagged")
    if sha256(ANNOTATIONS) != protected_hashes["annotations"] or sha256(RAW) != protected_hashes["raw"]:
        raise AssertionError("Raw OCR or annotation input changed")
    if any(sha256(SEED / name) != seed_hashes[name] for name in SEED_FILES):
        raise AssertionError("A seed SQL input changed")

    report["outputs"] = {
        "entities_csv_rows": len(written_entities), "aligned_crosswalk_rows": len(written_crosswalk),
        "guidelines_written": GUIDE_OUT.exists(), "annotation_csv_unchanged": True,
        "raw_ocr_unchanged": True, "seed_sql_unchanged": True,
        "aligned_crosswalk_sha256_after": sha256(CROSSWALK),
    }
    AUDIT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "seed_entities": len(entities), "entity_rows_total": len(written_entities),
        "ocr_rows": len(raw_rows), "nonempty_ocr_rows": report["ocr_counts"]["nonempty_ocr_rows"],
        "segments": report["ocr_counts"]["segments_from_production_segmenter"],
        "db_entities_seen": report["ocr_counts"]["seed_entities_seen"],
        "crosswalk_rows": len(written_crosswalk), "safe_mappings": report["crosswalk_alignment"]["safe_seed_mappings"],
        "corrected_slug_mappings": len(remaps),
        "missing_slug_classes": len(missing_after_remaps),
        "missing_classes_seen_in_ocr": sum(int(row["ocr_frequency"]) > 0 for row in missing_seed_slugs),
        "semantic_conflicts": len(existing_conflicts), "unresolved_classes": len(unresolved),
        "protected_annotation_and_raw_inputs_unchanged": True,
    }
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
