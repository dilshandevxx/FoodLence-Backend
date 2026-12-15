#!/usr/bin/env python3
"""Generate deterministic OCR-noise variants from reviewed training rows only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import shutil
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TRAIN_PATH = ROOT / "ml/data/splits/train.csv"
VAL_PATH = ROOT / "ml/data/splits/val.csv"
TEST_PATH = ROOT / "ml/data/test/ocr_ingredients.csv"
OUTPUT_PATH = ROOT / "ml/data/augmented/variants.csv"
REPORT_PATH = ROOT / "ml/data/augmented/augmentation_report.json"
BACKUP_PATH = ROOT / "ml/data/archive/variants_synthetic_backup.csv"
RANDOM_SEED = 5104
MIN_VARIANTS = 3000

OCR_ERRORS = {
    "o": ["0", "q"], "i": ["1", "l"], "l": ["1", "i"], "s": ["5"],
    "b": ["8", "6"], "a": ["4", "@"], "e": ["3"], "g": ["9", "6"],
    "t": ["7"], "p": ["9", "q"], "q": ["9", "p"], "c": ["("],
}
DIGIT_CONFUSABLES = {"0": ["O"], "1": ["I", "l"], "2": ["Z"], "5": ["S"], "6": ["G"], "8": ["B"], "9": ["g"]}
UNICODE_CONFUSABLES = {"a": "а", "e": "е", "o": "о", "p": "р", "c": "с", "x": "х", "y": "у", "i": "і"}
NOISE_OPERATIONS = ["char_substitution", "space_insertion", "space_removal", "digit_swap", "mixed_case", "unicode_confusables"]
FIELDS = [
    "variant_id", "original_id", "source_id", "variant_text", "original_text",
    "label", "fl_class_id", "entity_type", "is_precautionary", "variant_source",
    "variation_operations", "review_status", "parent_annotation_status",
    "parent_annotator", "normalized_original", "normalized_variant",
]


def normalize_for_leakage(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    return re.sub(r"\s+", " ", text).strip()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def apply_char_substitution(text: str, rng: random.Random) -> str:
    result = []
    for char in text:
        choices = OCR_ERRORS.get(char.casefold(), [])
        if choices and rng.random() < 0.22:
            replacement = rng.choice(choices)
            result.append(replacement.upper() if char.isupper() else replacement)
        else:
            result.append(char)
    return "".join(result)


def add_random_spaces(text: str, rng: random.Random, density: float = 0.12) -> str:
    result = []
    for index, char in enumerate(text):
        result.append(char)
        if char.isalnum() and index + 1 < len(text) and text[index + 1].isalnum() and rng.random() < density:
            result.append(" ")
    return "".join(result)


def remove_random_space(text: str, rng: random.Random) -> str:
    positions = [i for i, char in enumerate(text) if char.isspace()]
    if not positions:
        return text
    position = rng.choice(positions)
    return text[:position] + text[position + 1:]


def generate_variant(text: str, rng: random.Random) -> tuple[str, list[str]]:
    operations = rng.sample(NOISE_OPERATIONS, k=rng.randint(1, 4))
    for operation in operations:
        if operation == "char_substitution":
            text = apply_char_substitution(text, rng)
        elif operation == "space_insertion":
            text = add_random_spaces(text, rng)
        elif operation == "space_removal":
            text = remove_random_space(text, rng)
        elif operation == "digit_swap":
            text = "".join(rng.choice(DIGIT_CONFUSABLES[char]) if char in DIGIT_CONFUSABLES and rng.random() < .35 else char for char in text)
        elif operation == "mixed_case":
            text = "".join(char.swapcase() if char.isalpha() and rng.random() < .35 else char for char in text)
        elif operation == "unicode_confusables":
            text = "".join(UNICODE_CONFUSABLES.get(char.casefold(), char) if char.isalpha() and rng.random() < .10 else char for char in text)
    return text, operations


def stable_variant_id(original_id: str, source_id: str, label: str, variant_text: str, index: int) -> str:
    payload = "\0".join([original_id, source_id, label, variant_text, str(index)])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, default=TRAIN_PATH)
    parser.add_argument("--val", type=Path, default=VAL_PATH)
    parser.add_argument("--test", type=Path, default=TEST_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--backup", type=Path, default=BACKUP_PATH)
    parser.add_argument("--min-variants", type=int, default=MIN_VARIANTS)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--force", action="store_true", help="Overwrite an existing generated variants file when its backup already exists")
    args = parser.parse_args()

    train_rows = [r for r in read_csv(args.train) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label", "").strip()]
    val_rows = read_csv(args.val)
    test_rows = read_csv(args.test)
    if not train_rows:
        raise ValueError("No reviewed, labeled rows in train.csv")
    for row in train_rows:
        if not all(row.get(k, "").strip() for k in ("sample_id", "source_id", "text", "label")):
            raise ValueError("Training parents must have sample_id, source_id, text, and label")

    forbidden = {
        normalize_for_leakage(r.get("text", ""))
        for r in [*val_rows, *test_rows]
        if normalize_for_leakage(r.get("text", ""))
    }
    seen = set(forbidden)
    # Excluding all original training phrases avoids variants collapsing to any
    # original (including a different parent with the same phrase).
    seen.update(normalize_for_leakage(r["text"]) for r in train_rows)
    rng = random.Random(args.seed)
    variants: list[dict[str, Any]] = []
    attempts = 0
    max_attempts = max(args.min_variants * 250, 100_000)
    while len(variants) < args.min_variants and attempts < max_attempts:
        attempts += 1
        parent = rng.choice(train_rows)
        variant_text, operations = generate_variant(parent["text"], rng)
        normalized = normalize_for_leakage(variant_text)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        index = len(variants)
        variants.append({
            "variant_id": stable_variant_id(parent["sample_id"], parent["source_id"], parent["label"], variant_text, index),
            "original_id": parent["sample_id"], "source_id": parent["source_id"],
            "variant_text": variant_text, "original_text": parent["text"],
            "label": parent["label"], "fl_class_id": parent.get("fl_class_id", ""),
            "entity_type": parent.get("entity_type", "unknown"),
            "is_precautionary": parent.get("is_precautionary", "false"),
            "variant_source": "training_only_ocr_augmentation",
            "variation_operations": "|".join(operations),
            "review_status": "synthetic_variant_inherits_reviewed_parent_label",
            "parent_annotation_status": parent["annotation_status"],
            "parent_annotator": parent.get("annotator", ""),
            "normalized_original": normalize_for_leakage(parent["text"]),
            "normalized_variant": normalized,
        })
    if len(variants) < args.min_variants:
        raise RuntimeError(f"Generated only {len(variants)} of {args.min_variants} requested variants after {attempts} attempts; existing outputs were not changed")

    val_texts = {normalize_for_leakage(r.get("text", "")) for r in val_rows if normalize_for_leakage(r.get("text", ""))}
    test_texts = {normalize_for_leakage(r.get("text", "")) for r in test_rows if normalize_for_leakage(r.get("text", ""))}
    variant_texts = {r["normalized_variant"] for r in variants}
    overlaps = {"validation": len(variant_texts & val_texts), "test": len(variant_texts & test_texts)}
    if any(overlaps.values()):
        raise AssertionError(f"Generated variants leaked into evaluation splits: {overlaps}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        if args.backup.exists():
            if not args.force:
                raise FileExistsError(f"Backup already exists; pass --force to regenerate without replacing it: {args.backup}")
        else:
            args.backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.output, args.backup)
    write_csv(args.output, variants)

    train_ids = {r["source_id"] for r in train_rows}
    invalid_parents = sum(r["source_id"] not in train_ids or r["parent_annotation_status"] != "reviewed" for r in variants)
    if invalid_parents:
        raise AssertionError(f"{invalid_parents} variants do not derive from reviewed training parents")
    report = {
        "pipeline_version": "training-only OCR augmentation v2",
        "random_seed": args.seed,
        "train_input": str(args.train), "validation_input": str(args.val), "test_input": str(args.test),
        "train_parent_rows": len(train_rows), "validation_rows": len(val_rows), "test_rows": len(test_rows),
        "variant_count": len(variants),
        "variant_label_counts": dict(Counter(r["label"] for r in variants)),
        "attempts": attempts,
        "normalized_phrase_leakage": overlaps,
        "unique_variant_texts": len(variant_texts),
        "unique_variant_ids": len({r["variant_id"] for r in variants}),
        "all_parents_reviewed_and_from_train": invalid_parents == 0,
        "backup": str(args.backup) if args.backup.exists() else None,
        "limitations": ["Augmented texts are synthetic OCR-noise variants and inherit labels from human-reviewed train parents; they are not independent human-reviewed examples."],
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("train_parent_rows", "validation_rows", "test_rows", "variant_count", "normalized_phrase_leakage", "unique_variant_ids", "all_parents_reviewed_and_from_train", "backup")}, indent=2))


if __name__ == "__main__":
    main()
