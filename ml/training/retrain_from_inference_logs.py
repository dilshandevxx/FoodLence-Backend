"""Export inference-log review rows and retrain only from explicit human labels.

Examples:
  python ml/training/retrain_from_inference_logs.py --export-review-queue
  python ml/training/retrain_from_inference_logs.py --reviews ml/data/retraining/reviewed_labels.csv

The database view contains predictions, not ground truth. It is never trained
unless a reviewer supplies an explicit approved_label and review record.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parents[2]
if not __package__:
    sys.path.insert(0, str(ROOT))

from ml.training.calibrate_approved_model import APPROVAL_CSV, SEED, TEST, TRAIN, VAL

DATA = ROOT / "ml" / "data"
APPROVAL = ROOT / "review" / "taxonomy_freeze_approval.json"
DEFAULT_QUEUE = DATA / "retraining" / "inference_review_queue.csv"
REVIEW_FIELDS = ["scan_id", "scan_ingredient_id", "sample_id", "source_id", "text", "is_precautionary", "predicted_labels", "approved_label", "annotation_status", "reviewer", "reviewed_at", "notes"]


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text or "").casefold().split())


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def connect_db():
    # Read only DATABASE_URL from the ignored local .env, without printing it
    # and without overriding an explicitly set shell variable.
    if not os.getenv("DATABASE_URL"):
        env_path = ROOT / ".env"
        if env_path.is_file():
            for line in env_path.read_text(encoding="utf-8-sig").splitlines():
                key, separator, value = line.partition("=")
                if separator and key.strip() == "DATABASE_URL":
                    os.environ["DATABASE_URL"] = value.strip().strip("\"'")
                    break
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("Set DATABASE_URL before querying inference logs")
    try:
        import psycopg2
    except ImportError as exc:
        raise RuntimeError("Install psycopg2-binary to query PostgreSQL logs") from exc
    return psycopg2.connect(dsn, options="-c default_transaction_read_only=on", connect_timeout=10)


def fetch_logs() -> list[dict[str, str]]:
    sql = """
        SELECT v.log_id::text AS scan_id,
               si.scan_ingredient_id::text AS scan_ingredient_id,
               si.detected_text AS text,
               si.is_precautionary,
               COALESCE(
                   jsonb_agg(jsonb_build_object('slug', i.slug, 'method', sm.match_method::text, 'score', sm.match_score))
                       FILTER (WHERE i.slug IS NOT NULL),
                   '[]'::jsonb
               )::text AS predicted_labels
          FROM app.v_inference_logs v
          JOIN app.scan_ingredients si ON si.scan_id = v.log_id
          LEFT JOIN app.scan_matches sm ON sm.scan_ingredient_id = si.scan_ingredient_id
          LEFT JOIN kb.ingredients i ON i.ingredient_id = sm.ingredient_id
         GROUP BY v.log_id, si.scan_ingredient_id, si.position_index, si.detected_text, si.is_precautionary
         ORDER BY v.log_id, si.position_index
    """
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            columns = [d[0] for d in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        connection.close()
    for row in rows:
        row["sample_id"] = row["scan_ingredient_id"]
        # Same product/scan is always one group. Do not export user identifiers or full OCR text.
        row["source_id"] = row["scan_id"]
        row["is_precautionary"] = str(bool(row["is_precautionary"])).lower()
        row["approved_label"] = ""
        row["annotation_status"] = "pending_review"
        row["reviewer"] = ""
        row["reviewed_at"] = ""
        row["notes"] = ""
    return rows


def write_queue(rows: list[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite review queue: {path}")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=REVIEW_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def validate_reviews(review_path: Path, logs: list[dict[str, str]], approved: set[str]) -> list[dict[str, str]]:
    review_rows = read_csv(review_path)
    required = {"scan_id", "scan_ingredient_id", "approved_label", "annotation_status", "reviewer"}
    if not review_rows or not required.issubset(review_rows[0]):
        raise ValueError(f"Review CSV must contain: {', '.join(sorted(required))}")
    source = {(r["scan_id"], r["scan_ingredient_id"]): r for r in logs}
    result = []
    seen: set[tuple[str, str]] = set()
    for row in review_rows:
        if row.get("annotation_status", "").strip().casefold() != "reviewed":
            continue
        reviewer = row.get("reviewer", "").strip()
        slug = row.get("approved_label", "").strip()
        key = (row.get("scan_id", "").strip(), row.get("scan_ingredient_id", "").strip())
        if not reviewer or not slug:
            raise ValueError(f"Reviewed row {key} lacks reviewer or approved_label")
        if slug not in approved:
            raise ValueError(f"Reviewed row {key} uses a slug outside the approved taxonomy: {slug}")
        if key in seen:
            raise ValueError(f"Duplicate review record: {key}")
        seen.add(key)
        logged = source.get(key)
        if not logged:
            raise ValueError(f"Reviewed scan ingredient is not present in current logs: {key}")
        if not normalize(logged["text"]):
            raise ValueError("Empty logged phrase")
        provided_text = row.get("text", "").strip()
        if provided_text and normalize(provided_text) != normalize(logged["text"]):
            raise ValueError(f"Reviewed text does not match logged OCR segment for {key}")
        result.append({
            "sample_id": key[1], "source_id": key[0], "text": logged["text"], "label": slug,
            "annotation_status": "reviewed", "reviewer": reviewer,
            "is_precautionary": logged["is_precautionary"],
        })
    if not result:
        raise ValueError("No human-reviewed rows found; pending predictions are not training labels")
    return result


def candidate_split(base, additions):
    """Keep new reviews in fitting and hold back unseen phrases from separate families."""
    from ml.data.benchmark.prepare_benchmark import group
    from ml.training.train_temperature_model import partition

    fit, reserved = partition(base)
    fit = fit + additions
    phrases = {normalize(r["text"]) for r in fit}
    sources = {group(r["source_id"]) for r in fit}
    samples = {group(r["sample_id"]) for r in fit}
    cal = [r for r in reserved if normalize(r["text"]) not in phrases
           and group(r["source_id"]) not in sources and group(r["sample_id"]) not in samples]
    if len({r["label"] for r in cal}) < 2:
        raise ValueError("Insufficient independent calibration data")
    return fit, cal, len(reserved) - len(cal)


def check_holdout_ids(additions):
    from ml.data.benchmark.prepare_benchmark import group

    for path in (VAL, TEST):
        held = read_csv(path)
        for field in ("sample_id", "source_id"):
            if {group(r[field]) for r in held} & {group(r[field]) for r in additions}:
                raise ValueError(f"Review overlaps held-out {field}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-review-queue", action="store_true", help="Export pending per-ingredient review rows from app.v_inference_logs")
    parser.add_argument("--reviews", type=Path, help="CSV completed by a human reviewer; only reviewed rows with approved_label are used")
    parser.add_argument("--queue-output", type=Path, default=DEFAULT_QUEUE, help="Destination for a new pending review queue")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "ml" / "models" / "retrained", help="New artifact directory; existing output names are never overwritten")
    args = parser.parse_args()
    if not args.export_review_queue and args.reviews is None:
        parser.error("choose --export-review-queue or provide --reviews reviewed_labels.csv")
    logs = fetch_logs()
    if args.export_review_queue:
        write_queue(logs, args.queue_output.resolve())
        print(json.dumps({"exported_pending_rows": len(logs), "queue": str(args.queue_output), "training_performed": False, "reason": "Queue contains predictions only; human review is required."}, indent=2))
        return

    approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
    if approval.get("status") != "approved_by_deemantha" or approval.get("confirmed_label_contract") != "kb.ingredients.slug":
        raise ValueError("Approved taxonomy contract is missing")
    approved = set(approval["approved_slugs"])
    if len(approved) != 116 or approved != {
        r["slug"] for r in read_csv(APPROVAL_CSV)
        if r["in_db_seed"].lower() == r["approved_for_model"].lower() == "true"
    }:
        raise ValueError("Approval records disagree")
    new_rows = validate_reviews(args.reviews.resolve(), logs, approved)
    check_holdout_ids(new_rows)
    base = [r for r in read_csv(TRAIN) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in approved and r.get("text", "").strip()]
    merged: dict[tuple[str, str], dict[str, str]] = {}
    normalized_labels: dict[str, str] = {}
    for row in base + new_rows:
        key_text = normalize(row["text"])
        prior_label = normalized_labels.get(key_text)
        if prior_label and prior_label != row["label"]:
            raise ValueError(f"Conflicting labels for normalized phrase {key_text!r}: {prior_label} vs {row['label']}")
        normalized_labels[key_text] = row["label"]
        merged[(row.get("source_id", ""), key_text)] = row
    fresh_keys = {(row["source_id"], normalize(row["text"])) for row in new_rows}
    additions = [row for key, row in merged.items() if key in fresh_keys]
    original = [row for key, row in merged.items() if key not in fresh_keys]
    fit_rows, cal_rows, excluded = candidate_split(original, additions)
    from ml.data.benchmark.prepare_benchmark import group
    from ml.training.train_temperature_model import THRESHOLD, fit_temperature

    source_overlap = {group(r["source_id"]) for r in fit_rows} & {group(r["source_id"]) for r in cal_rows}
    phrase_overlap = {normalize(r["text"]) for r in fit_rows} & {normalize(r["text"]) for r in cal_rows}
    if source_overlap or phrase_overlap:
        raise ValueError("Calibration overlaps training data")
    model = fit_temperature(fit_rows, cal_rows, approved)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    version = f"0.4.0-candidate-{stamp}"
    outdir = args.output_dir.resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    model_path = outdir / f"ingredient_classifier_{stamp}.joblib"
    version_path = outdir / f"VERSION_{stamp}.txt"
    report_path = outdir / f"retraining_{stamp}.json"
    if any(p.exists() for p in (model_path, version_path, report_path)):
        raise FileExistsError("A retraining output with this version already exists")
    metadata = dict(version=version, label_contract="kb.ingredients.slug",
                    taxonomy_classes=sorted(approved), confidence_is_calibrated=True,
                    calibration="global temperature", temperature=model.temperature,
                    threshold=THRESHOLD, seed=SEED, candidate_only=True)
    bundle = {"pipeline": model, "classes": sorted(approved), "metadata": metadata}
    with model_path.open("xb") as stream:
        joblib.dump(bundle, stream)
    version_path.write_text(version + "\n", encoding="utf-8")
    report = {
        "version": version, "reviewer_rows_included": len(additions), "reviewer_count": len({r['reviewer'] for r in new_rows}),
        "base_reviewed_train_rows": len(base), "merged_unique_training_rows": len(merged),
        "output_classes": len(approved), "temperature": model.temperature,
        "calibration_supported_classes": len({r["label"] for r in cal_rows}),
        "excluded_calibration_rows": excluded,
        "fit_rows": len(fit_rows), "calibration_rows": len(cal_rows),
        "source_group_overlap": len(source_overlap), "normalized_phrase_overlap": len(phrase_overlap),
        "review_file_sha256": hashlib.sha256(args.reviews.read_bytes()).hexdigest(),
        "model_path": str(model_path), "version_path": str(version_path),
        "note": "Candidate artifact only. Re-run validation threshold sweep and final holdout report before deployment; this script does not use validation or test rows for fitting.",
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
