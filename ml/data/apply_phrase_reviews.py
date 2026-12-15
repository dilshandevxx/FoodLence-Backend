#!/usr/bin/env python3
"""Propagate explicit phrase decisions into OCR annotations.

Review `annotated/ocr_phrase_review_queue.csv` (or use `ml/data/review_ui.html`),
fill approved_* columns, then run:
  python ml/data/apply_phrase_reviews.py --reviewer YOUR_NAME --apply

Only decisions explicitly entered in the review queue are propagated. Exact
machine matches remain suggestions until a person checks them. This tool backs
up an existing annotation file before replacing it; preannotation never runs it.
"""
from __future__ import annotations

import argparse
import csv
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from ml.data.preannotate_ocr import (  # noqa: E402
    CROSSWALK, ENTITIES, MENTIONS_OUT, QUEUE_OUT, read_csv, write_csv,
)

ANNOTATIONS = ROOT / "ml" / "data" / "annotated" / "ocr_ingredients.csv"
ARCHIVE = ROOT / "ml" / "data" / "archive" / "ocr_ingredients_synthetic_backup.csv"
FIELDS = [
    "sample_id", "source_id", "text", "label", "fl_class_id",
    "entity_type", "is_precautionary", "annotation_status",
    "annotator", "notes", "rationale",
]
VALID_TYPES = {"ingredient", "additive", "unknown"}
VALID_STATUSES = {"reviewed", "ambiguous", "rejected"}


def _phrase_key(mention: dict[str, str]) -> str:
    key = mention.get("normalized_text", "")
    if not key:
        import re
        import unicodedata
        key = "[noise] " + re.sub(r"\s+", " ", unicodedata.normalize("NFKC", mention.get("text", "")).casefold()).strip()
    return key + (" [precautionary]" if mention.get("is_precautionary", "").casefold() == "true" else "")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=QUEUE_OUT)
    parser.add_argument("--mentions", type=Path, default=MENTIONS_OUT)
    parser.add_argument("--output", type=Path, default=ANNOTATIONS)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--reviewer", required=True, help="Default reviewer name/ID for explicitly approved decisions")
    parser.add_argument("--apply", action="store_true", help="Write output (otherwise only report rows that would be written)")
    args = parser.parse_args()

    default_reviewer = args.reviewer.strip()
    if not default_reviewer:
        raise ValueError("--reviewer must not be empty.")

    queue = read_csv(args.queue)
    mentions = read_csv(args.mentions)
    entities = [r for r in read_csv(ENTITIES) if r.get("in_db_seed", "").casefold() == "true"]
    valid_slugs = {r["slug"]: r.get("entity_type", "ingredient") for r in entities}
    class_by_slug = {r["database_slug"]: r["fl_class_id"] for r in read_csv(CROSSWALK) if r.get("database_slug")}

    decisions: dict[str, dict[str, str]] = {}
    for row in queue:
        status = row.get("approved_status", "").strip()
        label = row.get("approved_label", "").strip()
        entity_type = row.get("approved_entity_type", "").strip()
        if not status:
            continue
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid approved_status {status!r} for phrase {row.get('phrase_key')!r}")
        if label and label not in valid_slugs:
            raise ValueError(f"Label {label!r} is not a seeded entity slug")
        if label and not entity_type:
            entity_type = valid_slugs[label]
            row["approved_entity_type"] = entity_type
        if label and entity_type not in VALID_TYPES - {"unknown"}:
            raise ValueError(f"A labeled phrase needs entity_type ingredient or additive: {row.get('phrase_key')!r}")
        if status == "reviewed" and not label:
            raise ValueError(f"Reviewed decision requires approved_label: {row.get('phrase_key')!r}")
        if not row.get("reviewer", "").strip():
            row["reviewer"] = default_reviewer
        if status in {"ambiguous", "rejected"} and not entity_type:
            entity_type = "unknown"
            row["approved_entity_type"] = entity_type
        decisions[row["phrase_key"]] = row

    out_rows = []
    skipped = 0
    for mention in mentions:
        decision = decisions.get(_phrase_key(mention))
        if not decision:
            skipped += 1
            continue
        approved_label = decision.get("approved_label", "").strip()
        status = decision["approved_status"].strip()
        source_id = mention.get("source_id", "").strip() or mention["sample_id"]
        out_rows.append({
            "sample_id": mention["sample_id"],
            "source_id": source_id,
            "text": mention["text"],
            "label": approved_label,
            "fl_class_id": class_by_slug.get(approved_label, "") if approved_label else "",
            "entity_type": decision.get("approved_entity_type", "unknown").strip() or "unknown",
            "is_precautionary": mention["is_precautionary"],
            "annotation_status": status,
            "annotator": decision.get("reviewer", "").strip() or default_reviewer,
            "notes": decision.get("notes", "").strip(),
            "rationale": decision.get("rationale", "").strip(),
        })

    status_counts = Counter(r["annotation_status"] for r in out_rows)
    reviewed_labels = {r["label"] for r in out_rows if r["annotation_status"] == "reviewed" and r["label"]}
    print(
        f"Reviewed phrase decisions: {len(decisions)}; rows to write: {len(out_rows)}; "
        f"unreviewed mentions skipped: {skipped}"
    )
    print(
        f"Status breakdown: {dict(status_counts)}; "
        f"unique reviewed classes: {len(reviewed_labels)}; "
        f"unique source_ids: {len({r['source_id'] for r in out_rows})}"
    )

    if not args.apply:
        print("Dry run only. Add --apply to write the annotation CSV.")
        return

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        if args.archive.exists():
            raise FileExistsError(f"Refusing to overwrite existing backup: {args.archive}")
        args.archive.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.output, args.archive)
        print(f"Backed up existing annotations to {args.archive}")

    with args.output.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(out_rows)

    write_csv(args.queue, queue, list(queue[0].keys()) if queue else [])
    print(f"Wrote {len(out_rows)} annotations to {args.output}")


if __name__ == "__main__":
    main()
