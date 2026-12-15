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
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
TRAIN = DATA / "splits" / "train.csv"
APPROVAL = ROOT / "review" / "taxonomy_freeze_approval.json"
DEFAULT_QUEUE = DATA / "retraining" / "inference_review_queue.csv"
REVIEW_FIELDS = ["scan_id", "scan_ingredient_id", "sample_id", "source_id", "text", "is_precautionary", "predicted_labels", "approved_label", "annotation_status", "reviewer", "reviewed_at", "notes"]
MIN_SIDE = 5
SEED = 5104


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
    return psycopg2.connect(dsn)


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
    with path.open("w", encoding="utf-8", newline="") as stream:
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


def connected_groups(rows: list[dict[str, str]]) -> list[str]:
    """Keep same scan and identical normalized phrases in one calibration group."""
    parent: dict[str, str] = {}

    def find(value: str) -> str:
        parent.setdefault(value, value)
        if parent[value] != value:
            parent[value] = find(parent[value])
        return parent[value]

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    first_owner: dict[tuple[str, str], str] = {}
    row_ids = []
    for i, row in enumerate(rows):
        rid = f"row:{i}"
        row_ids.append(rid)
        source = f"source:{row.get('source_id', '')}"
        phrase = f"phrase:{normalize(row.get('text', ''))}"
        union(rid, source)
        union(rid, phrase)
        for kind, key in (("source", source), ("phrase", phrase)):
            token = (kind, key)
            if token in first_owner:
                union(rid, first_owner[token])
            else:
                first_owner[token] = rid
    return [find(rid) for rid in row_ids]


def grouped_calibration(rows: list[dict[str, str]], supported: set[str]):
    groups = connected_groups(rows)
    best = None
    best_score = (-1, -1)
    splitter = GroupShuffleSplit(n_splits=500, test_size=0.2, random_state=SEED)
    for fit_idx, cal_idx in splitter.split(rows, groups=groups):
        fit_counts: dict[str, int] = {}; cal_counts: dict[str, int] = {}
        fit_groups: dict[str, set[str]] = {}; cal_groups: dict[str, set[str]] = {}
        for idx in fit_idx:
            row = rows[idx]; label = row["label"]
            fit_counts[label] = fit_counts.get(label, 0) + 1
            fit_groups.setdefault(label, set()).add(row["source_id"])
        for idx in cal_idx:
            row = rows[idx]; label = row["label"]
            cal_counts[label] = cal_counts.get(label, 0) + 1
            cal_groups.setdefault(label, set()).add(row["source_id"])
        eligible = {c for c in supported if fit_counts.get(c, 0) >= MIN_SIDE and cal_counts.get(c, 0) >= MIN_SIDE and fit_groups.get(c) and cal_groups.get(c)}
        score = (len(eligible), sum(min(fit_counts[c], cal_counts[c]) for c in eligible))
        if score > best_score:
            best_score = score; best = (fit_idx, cal_idx, eligible)
    if not best or not best[2]:
        raise ValueError("Not enough source-separated reviewed data to calibrate any approved class")
    fit_idx, cal_idx, eligible = best
    fit_rows = [rows[i] for i in fit_idx if rows[i]["label"] in eligible]
    cal_rows = [rows[i] for i in cal_idx if rows[i]["label"] in eligible]
    fit_sources = {r["source_id"] for r in fit_rows}
    cal_sources = {r["source_id"] for r in cal_rows}
    fit_phrases = {normalize(r["text"]) for r in fit_rows}
    cal_phrases = {normalize(r["text"]) for r in cal_rows}
    if fit_sources & cal_sources or fit_phrases & cal_phrases:
        raise AssertionError("Source or normalized phrase leakage in calibration split")
    estimator = Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)),
        ("classifier", LinearSVC(C=1.0, class_weight="balanced", random_state=SEED)),
    ])
    X = [r["text"] for r in fit_rows + cal_rows]
    y = [r["label"] for r in fit_rows + cal_rows]
    fit_size = len(fit_rows)
    model = CalibratedClassifierCV(estimator=estimator, method="sigmoid", cv=[(list(range(fit_size)), list(range(fit_size, len(X))))], ensemble=True)
    model.fit(X, y)
    return model, eligible, fit_rows, cal_rows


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
    new_rows = validate_reviews(args.reviews.resolve(), logs, approved)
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
    training_rows = list(merged.values())
    supported = {r["label"] for r in training_rows}
    model, calibrated, fit_rows, cal_rows = grouped_calibration(training_rows, supported)
    unsupported = sorted(approved - calibrated)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    version = f"0.3.2-retrained-{stamp}"
    outdir = args.output_dir.resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    model_path = outdir / f"ingredient_classifier_{stamp}.joblib"
    version_path = outdir / f"VERSION_{stamp}.txt"
    report_path = outdir / f"retraining_{stamp}.json"
    if any(p.exists() for p in (model_path, version_path, report_path)):
        raise FileExistsError("A retraining output with this version already exists")
    bundle = {"pipeline": model, "classes": sorted(calibrated), "metadata": {"version": version, "label_contract": "kb.ingredients.slug", "taxonomy_classes": sorted(approved), "calibrated_classes": sorted(calibrated), "fallback_classes": unsupported, "confidence_is_calibrated": True}}
    joblib.dump(bundle, model_path)
    version_path.write_text(version + "\n", encoding="utf-8")
    report = {
        "version": version, "reviewer_rows_included": len(new_rows), "reviewer_count": len({r['reviewer'] for r in new_rows}),
        "base_reviewed_train_rows": len(base), "merged_unique_training_rows": len(training_rows), "calibration_supported_classes": len(calibrated), "fallback_classes": unsupported,
        "fit_rows": len(fit_rows), "calibration_rows": len(cal_rows), "source_group_overlap": 0, "normalized_phrase_overlap": 0,
        "review_file_sha256": hashlib.sha256(args.reviews.read_bytes()).hexdigest(),
        "model_path": str(model_path), "version_path": str(version_path),
        "note": "Candidate artifact only. Re-run validation threshold sweep and final holdout report before deployment; this script does not use validation or test rows for fitting.",
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
