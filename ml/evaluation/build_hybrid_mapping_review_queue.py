"""Build an inactive human-review queue from hybrid test errors; never activates mappings."""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def review_reason(text: str, predicted: str, method: str) -> tuple[str, str]:
    normalized = " ".join(text.casefold().split())
    if re.fullmatch(r"(?:ins\s*)?\d{3,4}[a-z]?", normalized):
        return "numeric_additive_code_without_explicit_e_prefix", "Verify the code against an authoritative additive reference and database e_number before proposing a deterministic code rule."
    if predicted and predicted != "__UNMATCHED__":
        return "wrong_candidate_class", "Review whether the observed phrase is genuinely equivalent to the annotated class or whether the label/model prediction is wrong."
    if re.search(r"\b(?:liquid glucose|vegetable glycerin|chocolate liquor|vitamin b2|eggs?)\b", normalized):
        return "possible_name_or_synonym_gap", "Check the seed canonical name and authoritative reference; keep inactive until reviewed."
    if re.search(r"[.0-9]|\b(?:gam|pecin|vanilia|mmaida)\b", normalized):
        return "possible_ocr_or_punctuation_variant", "Compare against the original packaging crop and annotation; do not normalize away potentially meaningful text."
    return "unmatched_phrase_requires_review", "Inspect original image and verify the phrase-to-class relationship before any alias proposal."


def build(source: Path, output: Path) -> int:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = defaultdict(list)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    for row in read_rows(source):
        if row.get("case_type") not in {"unmatched", "wrong_prediction"}:
            continue
        key = (row.get("observed_text", "").strip(), row.get("gold_slug", "").strip(), row.get("predicted_slug", "").strip(), row.get("match_method", "").strip())
        grouped[key].append(row)
    fields = ["candidate_phrase", "annotated_class_candidate", "current_prediction", "current_method", "occurrence_count", "review_reason", "review_instructions", "sample_ids", "source_ids", "evidence_source", "review_status", "activation_status"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for (phrase, gold, predicted, method), rows in sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0][0].casefold(), item[0][1])):
            reason, instructions = review_reason(phrase, predicted, method)
            writer.writerow({
                "candidate_phrase": phrase,
                "annotated_class_candidate": gold,
                "current_prediction": "" if predicted == "__UNMATCHED__" else predicted,
                "current_method": method,
                "occurrence_count": len(rows),
                "review_reason": reason,
                "review_instructions": instructions,
                "sample_ids": "|".join(sorted({r.get("sample_id", "") for r in rows if r.get("sample_id")})),
                "source_ids": "|".join(sorted({r.get("source_id", "") for r in rows if r.get("source_id")})),
                "evidence_source": f"internal test error file sha256:{source_hash}",
                "review_status": "not_human_reviewed",
                "activation_status": "inactive_no_mapping_changed",
            })
    return len(grouped)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--errors", type=Path, default=ROOT / "ml/reports/hybrid_pipeline_evaluation/hybrid_error_cases.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "ml/reports/hybrid_pipeline_evaluation/hybrid_mapping_review_queue.csv")
    args = parser.parse_args()
    print(f"Created {build(args.errors.resolve(), args.output.resolve())} inactive phrase/class review candidates at {args.output}")


if __name__ == "__main__":
    main()
