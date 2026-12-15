#!/usr/bin/env python3
"""Create deterministic source-aware splits from reviewed OCR annotations.

Example:
  python ml/data/create_splits.py --input ml/data/annotated/ocr_ingredients.csv \
      --output-dir ml/data/splits --holdout-output ml/data/test/ocr_ingredients.csv

Only reviewed rows with a nonempty label are eligible. Existing holdout data is
backed up before it is replaced when --holdout-output is supplied.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

RANDOM_SEED = 5104
SPLIT_RATIOS = {"train": 0.70, "val": 0.15, "test": 0.15}
DEFAULT_BACKUP = Path("ml/data/archive/test_ocr_ingredients_synthetic_backup.csv")


def normalize_for_leakage(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    return re.sub(r"\s+", " ", text).strip()


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def filter_reviewed(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], dict[str, int]]:
    eligible: list[dict[str, str]] = []
    exclusion_counts: Counter[str] = Counter()
    for row in rows:
        status = (row.get("annotation_status") or "").strip().casefold()
        label = (row.get("label") or "").strip()
        if status != "reviewed":
            exclusion_counts[f"status_{status or 'missing'}"] += 1
        elif not label:
            exclusion_counts["reviewed_missing_label"] += 1
        else:
            eligible.append(row)
    return eligible, dict(exclusion_counts)


def _split_objective(
    sizes: dict[str, int],
    class_counts: dict[str, Counter[str]],
    target_sizes: dict[str, float],
    target_classes: dict[str, dict[str, float]],
) -> float:
    size_cost = sum(((sizes[s] - target_sizes[s]) / max(target_sizes[s], 1.0)) ** 2 for s in SPLIT_RATIOS)
    label_cost = 0.0
    for split in SPLIT_RATIOS:
        for label, target in target_classes[split].items():
            # Scale by the target count so rare classes contribute without
            # allowing one impossible singleton to dominate all split sizes.
            label_cost += ((class_counts[split][label] - target) ** 2) / max(target, 1.0)
    return 2.0 * size_cost + label_cost / max(len(target_classes["train"]), 1)


def stratified_group_split(rows: list[dict[str, str]], seed: int = RANDOM_SEED) -> dict[str, list[dict[str, str]]]:
    """Greedy deterministic multi-label stratification with indivisible source groups."""
    by_source: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        source_id = (row.get("source_id") or "").strip()
        sample_id = (row.get("sample_id") or "").strip()
        if not source_id or not sample_id:
            raise ValueError("Eligible reviewed rows must have nonempty source_id and sample_id")
        by_source[source_id].append(row)

    sample_sources: dict[str, set[str]] = defaultdict(set)
    for source_id, group_rows in by_source.items():
        for row in group_rows:
            sample_sources[row["sample_id"].strip()].add(source_id)
    cross_source_samples = {sample: sources for sample, sources in sample_sources.items() if len(sources) > 1}
    if cross_source_samples:
        examples = list(cross_source_samples.items())[:5]
        raise ValueError(f"sample_id maps to multiple source_id groups; refusing leakage: {examples}")

    classes_by_group: dict[str, Counter[str]] = {
        source: Counter(row["label"].strip() for row in group_rows)
        for source, group_rows in by_source.items()
    }
    all_class_counts: Counter[str] = Counter()
    for counts in classes_by_group.values():
        all_class_counts.update(counts)
    total_rows = len(rows)
    target_sizes = {name: total_rows * ratio for name, ratio in SPLIT_RATIOS.items()}
    target_classes = {
        split: {label: count * ratio for label, count in all_class_counts.items()}
        for split, ratio in SPLIT_RATIOS.items()
    }

    label_group_frequency = Counter(label for counts in classes_by_group.values() for label in counts)
    best: tuple[float, dict[str, list[str]]] | None = None
    names = list(SPLIT_RATIOS)
    # Multiple seeded tie orders improve the approximate stratification while
    # preserving a deterministic result for the fixed seed.
    for attempt in range(32):
        rng = random.Random(seed + attempt)
        tie_break = {source: rng.random() for source in by_source}
        ordered = sorted(
            by_source,
            key=lambda source: (
                min(label_group_frequency[label] for label in classes_by_group[source]),
                -sum(1 / label_group_frequency[label] for label in classes_by_group[source]),
                -len(by_source[source]),
                tie_break[source],
            ),
        )
        sizes = {name: 0 for name in names}
        class_counts = {name: Counter() for name in names}
        assigned = {name: [] for name in names}
        for source in ordered:
            group_size = len(by_source[source])
            group_classes = classes_by_group[source]
            choices: list[tuple[float, float, str]] = []
            for split in names:
                sizes[split] += group_size
                class_counts[split].update(group_classes)
                score = _split_objective(sizes, class_counts, target_sizes, target_classes)
                sizes[split] -= group_size
                class_counts[split].subtract(group_classes)
                # Prefer a less-filled split when projected objectives tie.
                choices.append((score, sizes[split] / max(target_sizes[split], 1.0), split))
            _, _, chosen = min(choices)
            assigned[chosen].append(source)
            sizes[chosen] += group_size
            class_counts[chosen].update(group_classes)
        objective = _split_objective(sizes, class_counts, target_sizes, target_classes)
        if best is None or objective < best[0]:
            best = (objective, assigned)

    assert best is not None
    result = {
        split: [row for source in best[1][split] for row in by_source[source]]
        for split in names
    }
    return result


def _set_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _audit(splits: dict[str, list[dict[str, str]]]) -> dict[str, Any]:
    names = list(SPLIT_RATIOS)
    identities = {
        name: {
            "source_ids": {row["source_id"] for row in rows},
            "sample_ids": {row["sample_id"] for row in rows},
            "normalized_texts": {normalize_for_leakage(row["text"]) for row in rows if normalize_for_leakage(row["text"])},
        }
        for name, rows in splits.items()
    }
    overlaps: dict[str, dict[str, int]] = {}
    for field in ("source_ids", "sample_ids", "normalized_texts"):
        overlaps[field] = {}
        for i, left in enumerate(names):
            for right in names[i + 1:]:
                overlaps[field][f"{left}_{right}"] = len(identities[left][field] & identities[right][field])
    class_counts = {name: dict(Counter(row["label"] for row in rows)) for name, rows in splits.items()}
    all_classes = sorted(set().union(*(set(v) for v in class_counts.values())))
    per_split_classes = {name: sorted(class_counts[name]) for name in names}
    class_coverage = {
        "total_classes": len(all_classes),
        "classes_per_split": {name: len(per_split_classes[name]) for name in names},
        "absent_from_train": sorted(set(all_classes) - set(class_counts["train"])),
        "absent_from_validation": sorted(set(all_classes) - set(class_counts["val"])),
        "absent_from_test": sorted(set(all_classes) - set(class_counts["test"])),
        "single_occurrence_in_full_pool": sorted(label for label in all_classes if sum(class_counts[s].get(label, 0) for s in names) == 1),
    }
    return {
        "split_sizes": {name: len(splits[name]) for name in names},
        "unique_source_ids_per_split": {name: len(identities[name]["source_ids"]) for name in names},
        "class_counts_per_split": class_counts,
        "class_coverage": class_coverage,
        "overlap_counts": overlaps,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("ml/data/annotated/ocr_ingredients.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("ml/data/splits"))
    parser.add_argument("--holdout-output", type=Path, default=Path("ml/data/test/ocr_ingredients.csv"))
    parser.add_argument("--holdout-backup", type=Path, default=DEFAULT_BACKUP)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    args = parser.parse_args()

    fields, all_rows = read_csv(args.input)
    eligible, excluded = filter_reviewed(all_rows)
    if not eligible:
        raise ValueError("No reviewed rows with labels were found")
    splits = stratified_group_split(eligible, args.seed)
    audit = _audit(splits)
    required_zero = ("source_ids", "sample_ids")
    if any(audit["overlap_counts"][field][pair] for field in required_zero for pair in audit["overlap_counts"][field]):
        raise AssertionError("Source or sample ID leakage detected; refusing to write splits")
    if any(not splits[name] for name in SPLIT_RATIOS):
        raise ValueError("At least one split is empty")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in splits.items():
        write_csv(args.output_dir / f"{name}.csv", rows, fields)

    # Preserve the old holdout only if this destination has not been used for a backup.
    if args.holdout_output.exists():
        if args.holdout_backup.exists():
            raise FileExistsError(f"Refusing to replace existing backup: {args.holdout_backup}")
        args.holdout_backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.holdout_output, args.holdout_backup)
    write_csv(args.holdout_output, splits["test"], fields)

    report = {
        "pipeline_version": "FoodLence real OCR leakage-aware splits",
        "data_provenance": "human_reviewed_real_ocr_annotations",
        "input_file": str(args.input),
        "input_sha256": _set_hash(args.input),
        "holdout_file": str(args.holdout_output),
        "previous_holdout_backup": str(args.holdout_backup) if args.holdout_backup.exists() else None,
        "random_seed": args.seed,
        "split_ratios_target": SPLIT_RATIOS,
        "split_method": "seeded greedy multi-label stratification with indivisible source_id groups; 32 deterministic tie-order attempts",
        "total_input_rows": len(all_rows),
        "eligible_reviewed_rows": len(eligible),
        "excluded_rows": excluded,
        "unique_source_ids": len({row["source_id"] for row in eligible}),
        "split_sizes": audit["split_sizes"],
        "unique_source_ids_per_split": audit["unique_source_ids_per_split"],
        "class_counts_per_split": audit["class_counts_per_split"],
        "class_coverage": audit["class_coverage"],
        "leakage_audit": audit["overlap_counts"],
        "limitations": [
            "A source_id is the grouping unit; source groups are indivisible, so row ratios are approximate.",
            "Many product/source groups contain multiple labels; multi-label distribution is approximate.",
            "Classes with one or very few reviewed occurrences cannot be represented in every split without leakage or duplication.",
            "Normalized text overlap is reported but not prohibited because short ingredient phrases naturally recur across products.",
        ],
    }
    (args.output_dir / "split_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"split_sizes": report["split_sizes"], "classes_per_split": report["class_coverage"]["classes_per_split"], "leakage_audit": report["leakage_audit"], "class_coverage": report["class_coverage"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
