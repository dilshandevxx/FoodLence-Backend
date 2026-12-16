"""Build a source-group-separated, sigmoid-calibrated approved-taxonomy model."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
from pathlib import Path

import joblib
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
APPROVAL_JSON = ROOT / "review" / "taxonomy_freeze_approval.json"
APPROVAL_CSV = ROOT / "review" / "taxonomy_freeze_review_approved.csv"
TRAIN = DATA / "splits" / "train.csv"
VAL = DATA / "splits" / "val.csv"
TEST = DATA / "splits" / "test.csv"
MODEL_OUT = ROOT / "ml" / "models" / "legacy" / "ingredient_classifier_116_recall_calibrated.joblib"
REPORT_OUT = ROOT / "ml" / "reports" / "taxonomy_116_recall_calibration_metrics.json"
VERSION_OUT = ROOT / "ml" / "models" / "legacy" / "VERSION_116_RECALL_CALIBRATED"
SEED = 5104
MIN_ROWS_PER_SIDE = 5
N_SPLITS = 500


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def metrics(model, rows, classes: set[str]) -> dict:
    rows = [r for r in rows if r["label"] in classes]
    y = [r["label"] for r in rows]
    pred = model.predict([r["text"] for r in rows])
    labels = sorted(set(y))
    p, r, f, support = precision_recall_fscore_support(y, pred, labels=labels, average=None, zero_division=0)
    pm, rm, fm, _ = precision_recall_fscore_support(y, pred, labels=labels, average="macro", zero_division=0)
    _, _, fw, _ = precision_recall_fscore_support(y, pred, labels=labels, average="weighted", zero_division=0)
    _, _, fi, _ = precision_recall_fscore_support(y, pred, labels=labels, average="micro", zero_division=0)
    return {
        "rows": len(rows), "classes": len(labels), "accuracy": float(accuracy_score(y, pred)),
        "macro_f1": float(fm), "weighted_f1": float(fw), "micro_f1": float(fi),
        "macro_precision": float(pm), "macro_recall": float(rm),
        "per_class": {label: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(support[i])} for i, label in enumerate(labels)},
    }


def main() -> None:
    for path in (MODEL_OUT, REPORT_OUT, VERSION_OUT):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    approval = json.loads(APPROVAL_JSON.read_text(encoding="utf-8"))
    if approval.get("status") != "approved_by_deemantha" or approval.get("confirmed_label_contract") != "kb.ingredients.slug":
        raise ValueError("Missing approved taxonomy or slug contract")
    approved = set(approval["approved_slugs"])
    approved_csv = {r["slug"] for r in read_csv(APPROVAL_CSV) if r["in_db_seed"].lower() == "true" and r["approved_for_model"].lower() == "true"}
    if approved != approved_csv or len(approved) != 116:
        raise ValueError("Approved CSV and JSON do not match the 116-class approval")

    raw_train = read_csv(TRAIN)
    train = [r for r in raw_train if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in approved and r.get("text", "").strip() and r.get("source_id", "").strip()]
    val = [r for r in read_csv(VAL) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in approved and r.get("text", "").strip()]
    test = [r for r in read_csv(TEST) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in approved and r.get("text", "").strip()]
    labels = sorted({r["label"] for r in train})
    groups = [r["source_id"] for r in train]
    best = None
    best_score = (-1, -1)
    splitter = GroupShuffleSplit(n_splits=N_SPLITS, test_size=0.2, random_state=SEED)
    for base_idx, cal_idx in splitter.split(train, groups=groups):
        base_counts: dict[str, int] = {}
        cal_counts: dict[str, int] = {}
        base_groups: dict[str, set[str]] = {}
        cal_groups: dict[str, set[str]] = {}
        for i in base_idx:
            row = train[i]; label = row["label"]
            base_counts[label] = base_counts.get(label, 0) + 1
            base_groups.setdefault(label, set()).add(row["source_id"])
        for i in cal_idx:
            row = train[i]; label = row["label"]
            cal_counts[label] = cal_counts.get(label, 0) + 1
            cal_groups.setdefault(label, set()).add(row["source_id"])
        eligible = [label for label in labels if base_counts.get(label, 0) >= MIN_ROWS_PER_SIDE and cal_counts.get(label, 0) >= MIN_ROWS_PER_SIDE and base_groups.get(label) and cal_groups.get(label)]
        score = (len(eligible), sum(min(base_counts.get(label, 0), cal_counts.get(label, 0)) for label in eligible))
        if score > best_score:
            best_score = score
            best = (base_idx, cal_idx, eligible)
    if best is None or not best[2]:
        raise ValueError("No class has enough source-separated calibration data")
    base_idx, cal_idx, eligible_list = best
    eligible = set(eligible_list)
    base_rows = [train[i] for i in base_idx if train[i]["label"] in eligible]
    cal_rows = [train[i] for i in cal_idx if train[i]["label"] in eligible]
    if {r["source_id"] for r in base_rows} & {r["source_id"] for r in cal_rows}:
        raise AssertionError("Source leakage between model fitting and calibration partitions")

    estimator = Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)),
        ("classifier", LinearSVC(class_weight="balanced", random_state=SEED)),
    ])
    model = CalibratedClassifierCV(estimator=estimator, method="sigmoid", cv=[(
        list(range(len(base_rows))), list(range(len(base_rows), len(base_rows) + len(cal_rows)))
    )], ensemble=True)
    X = [r["text"] for r in base_rows + cal_rows]
    y = [r["label"] for r in base_rows + cal_rows]
    model.fit(X, y)
    model_classes = set(model.classes_)
    if model_classes != eligible:
        raise ValueError(f"Calibrator class mismatch: expected {len(eligible)}, got {len(model_classes)}")
    val_eval = metrics(model, val, eligible)
    test_eval = metrics(model, test, eligible)
    unsupported = sorted(approved - eligible)
    paths = [APPROVAL_JSON, APPROVAL_CSV, TRAIN, VAL, TEST]
    report = {
        "version": "0.3.1-taxonomy116-recall-calibrated-linearsvc",
        "calibration": {"method": "sigmoid (Platt) via CalibratedClassifierCV", "estimator": "balanced LinearSVC C=1.0", "selection": "source_id-disjoint GroupShuffleSplit from training split", "seed": SEED, "attempts": N_SPLITS, "minimum_rows_per_class_per_side": MIN_ROWS_PER_SIDE, "base_rows": len(base_rows), "calibration_rows": len(cal_rows), "base_source_groups": len({r['source_id'] for r in base_rows}), "calibration_source_groups": len({r['source_id'] for r in cal_rows}), "source_group_overlap": 0},
        "taxonomy": {"reviewer": approval["reviewer"], "review_date": approval["review_date"], "label_contract": approval["confirmed_label_contract"], "approved_classes": len(approved), "calibrated_classes": len(eligible), "fallback_required_classes": unsupported},
        "runtime": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
        "input_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in paths},
        "evaluation_rows_excluded_unapproved_or_unsupported": {"validation": len(read_csv(VAL)) - len([r for r in val if r['label'] in eligible]), "test": len(read_csv(TEST)) - len([r for r in test if r['label'] in eligible])},
        "validation": val_eval,
        "test": test_eval,
        "limitations": ["Only classes with at least five reviewed training rows on each source-disjoint side were calibrated.", "Classes listed as fallback_required_classes must use deterministic knowledge-base matching; model probabilities are not provided for them.", "Validation and test were not used for fitting or calibration.", "Calibration data comes from the existing training split and is separated by source_id; phrase-level duplicates can still occur across the pre-existing train/validation/test splits."],
    }
    joblib.dump({"pipeline": model, "classes": sorted(eligible), "metadata": {"version": report["version"], "label_contract": "kb.ingredients.slug", "taxonomy_classes": sorted(approved), "calibrated_classes": sorted(eligible), "fallback_classes": unsupported, "confidence_is_calibrated": True}}, MODEL_OUT)
    REPORT_OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    VERSION_OUT.write_text(report["version"] + "\n", encoding="utf-8")
    print(json.dumps({"model": str(MODEL_OUT.relative_to(ROOT)), "report": str(REPORT_OUT.relative_to(ROOT)), "approved_classes": len(approved), "calibrated_classes": len(eligible), "fallback_classes": len(unsupported), "base_rows": len(base_rows), "calibration_rows": len(cal_rows), "source_overlap": 0, "validation_macro_f1": val_eval["macro_f1"], "test_macro_f1": test_eval["macro_f1"]}, indent=2))


if __name__ == "__main__":
    main()
