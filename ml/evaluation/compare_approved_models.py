"""Compare TF-IDF LinearSVC, Logistic Regression, and ComplementNB."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import statistics
import time
from pathlib import Path

import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
APPROVAL_JSON = ROOT / "review" / "taxonomy_freeze_approval.json"
APPROVAL_CSV = ROOT / "review" / "taxonomy_freeze_review_approved.csv"
TRAIN = DATA / "splits" / "train.csv"
VAL = DATA / "splits" / "val.csv"
ENTITY_PATH = DATA / "entities.csv"
REPORT_JSON = ROOT / "ml" / "reports" / "approved_model_comparison.json"
REPORT_CSV = ROOT / "ml" / "reports" / "approved_model_comparison.csv"
SEED = 5104
CV_FOLDS = 5


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def valid_reviewed(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [r for r in rows if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label", "").strip() and r.get("text", "").strip()]


def val_metrics(model, rows: list[dict[str, str]], allergen_classes: set[str]) -> dict:
    y_true = [r["label"] for r in rows]
    y_pred = model.predict([r["text"] for r in rows])
    labels = sorted(set(y_true))
    pm, rm, fm, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    _, _, fw, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="weighted", zero_division=0)
    _, _, fi, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="micro", zero_division=0)
    _, recall, _, support = precision_recall_fscore_support(y_true, y_pred, labels=labels, average=None, zero_division=0)
    per_class = {label: {"recall": float(recall[i]), "support": int(support[i])} for i, label in enumerate(labels)}
    allergen_eval = sorted(set(labels) & allergen_classes)
    allergen_recall = sum(per_class[c]["recall"] for c in allergen_eval) / len(allergen_eval) if allergen_eval else None
    return {
        "rows": len(rows), "classes": len(labels), "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(fm), "weighted_f1": float(fw), "micro_f1": float(fi),
        "macro_precision": float(pm), "macro_recall": float(rm),
        "allergen_class_recall": allergen_recall, "allergen_classes_evaluated": len(allergen_eval),
        "classes_absent_from_training": sorted(set(labels) - set(model.classes_)),
        "per_class_recall": per_class,
    }


def main() -> None:
    for path in (REPORT_JSON, REPORT_CSV):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    approval = json.loads(APPROVAL_JSON.read_text(encoding="utf-8"))
    if approval.get("status") != "approved_by_deemantha" or approval.get("confirmed_label_contract") != "kb.ingredients.slug":
        raise ValueError("Approved taxonomy/slug contract is unavailable")
    approved = set(approval["approved_slugs"])
    approval_rows = read_csv(APPROVAL_CSV)
    csv_approved = {r["slug"] for r in approval_rows if r.get("in_db_seed", "").lower() == "true" and r.get("approved_for_model", "").lower() == "true"}
    if approved != csv_approved or len(approved) != 116:
        raise ValueError("Approval CSV and JSON mismatch")
    train = [r for r in valid_reviewed(read_csv(TRAIN)) if r["label"] in approved and r.get("source_id", "").strip()]
    val = [r for r in valid_reviewed(read_csv(VAL)) if r["label"] in approved]
    labels = {r["label"] for r in train}
    if labels != approved:
        raise ValueError(f"Training labels do not cover all approved classes: {len(approved-labels)} missing")
    groups = [r["source_id"] for r in train]
    if len(set(groups)) < CV_FOLDS:
        raise ValueError("Not enough source groups for grouped cross-validation")
    cv = list(GroupKFold(n_splits=CV_FOLDS).split([r["text"] for r in train], [r["label"] for r in train], groups))
    for train_idx, valid_idx in cv:
        overlap = {groups[i] for i in train_idx} & {groups[i] for i in valid_idx}
        if overlap:
            raise AssertionError("Group leakage detected in CV split")

    entities = read_csv(ENTITY_PATH)
    allergen_classes = {r["slug"] for r in entities if r.get("slug") in approved and (r.get("ingredient_type") == "allergen_source" or json.loads(r.get("allergen_groups") or "[]"))}
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)
    specs = {
        "LinearSVC": (LinearSVC(random_state=SEED), {"classifier__C": [0.5, 1.0, 2.0]}),
        "LogisticRegression": (LogisticRegression(max_iter=3000, solver="lbfgs", random_state=SEED), {"classifier__C": [0.5, 1.0, 2.0]}),
        "ComplementNB": (ComplementNB(), {"classifier__alpha": [0.1, 0.5, 1.0]}),
    }
    X_train = [r["text"] for r in train]
    y_train = [r["label"] for r in train]
    X_val = [r["text"] for r in val]
    results = {}
    compact = []
    for name, (classifier, grid) in specs.items():
        pipeline = Pipeline([("tfidf", vectorizer), ("classifier", classifier)])
        search = GridSearchCV(pipeline, grid, scoring="f1_macro", cv=cv, refit=True, n_jobs=-1, return_train_score=False, error_score="raise")
        search.fit(X_train, y_train)
        model = search.best_estimator_
        validation = val_metrics(model, val, allergen_classes)
        probes = X_val[: min(300, len(X_val))]
        for _ in range(2):
            model.predict(probes)
        timings = []
        for _ in range(5):
            start = time.perf_counter()
            model.predict(probes)
            timings.append((time.perf_counter() - start) * 1000 / len(probes))
        latency = {"samples_per_run": len(probes), "runs": len(timings), "median_ms_per_sample": statistics.median(timings), "p95_ms_per_sample": sorted(timings)[-1]}
        cv_scores = [float(search.cv_results_["split%d_test_score" % i][search.best_index_]) for i in range(CV_FOLDS)]
        results[name] = {"best_params": search.best_params_, "cv_macro_f1_mean": float(search.best_score_), "cv_macro_f1_std": float(statistics.stdev(cv_scores)), "cv_fold_macro_f1": cv_scores, "validation": validation, "cpu_latency": latency}
        compact.append({"model": name, "best_params": json.dumps(search.best_params_, sort_keys=True), "cv_macro_f1_mean": float(search.best_score_), "cv_macro_f1_std": float(statistics.stdev(cv_scores)), "val_macro_f1": validation["macro_f1"], "val_weighted_f1": validation["weighted_f1"], "val_allergen_recall": validation["allergen_class_recall"], "median_ms_per_sample": latency["median_ms_per_sample"], "p95_ms_per_sample": latency["p95_ms_per_sample"]})

    winner = max(results, key=lambda n: (results[n]["cv_macro_f1_mean"], results[n]["validation"]["allergen_class_recall"] or 0, results[n]["validation"]["macro_f1"]))
    paths = [APPROVAL_JSON, APPROVAL_CSV, TRAIN, VAL, ENTITY_PATH]
    report = {
        "version": "approved-116-model-comparison-v1", "taxonomy": {"classes": len(approved), "label_contract": approval["confirmed_label_contract"], "approval_date": approval["review_date"]},
        "data": {"train_rows": len(train), "train_classes": len(labels), "source_groups": len(set(groups)), "validation_rows": len(val), "validation_classes": len({r["label"] for r in val}), "validation_untouched_during_grid_search": True, "test_split_used": False},
        "cross_validation": {"method": "5-fold GroupKFold by source_id", "seed": SEED, "group_overlap_per_fold": [0] * CV_FOLDS, "scoring": "macro F1 over labels represented in each fold's ground truth"},
        "allergen_classes": sorted(allergen_classes), "models": results, "selected_by_cv": winner,
        "selection_reason": "Highest mean source-grouped CV macro-F1; validation metrics, allergen recall, and CPU latency are reported as secondary diagnostics.",
        "runtime": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
        "input_sha256": {str(p.relative_to(ROOT)): digest(p) for p in paths},
        "limitations": ["Rare labels may be absent from a fold's training partition; fold-level macro-F1 is averaged over labels present in that fold's ground truth.", "Existing train/validation splits may share normalized ingredient phrases across different source_id values.", "Validation results are diagnostics, not used to select grid parameters; the held-out test split was not accessed.", "CPU latency is measured in this local environment on 300 validation texts; it is not a mobile-device benchmark."],
    }
    with REPORT_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(compact[0]))
        writer.writeheader(); writer.writerows(compact)
    REPORT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"comparison_csv": str(REPORT_CSV.relative_to(ROOT)), "report": str(REPORT_JSON.relative_to(ROOT)), "selected_by_cv": winner, "models": {n: {"cv_macro_f1": round(m["cv_macro_f1_mean"], 4), "val_macro_f1": round(m["validation"]["macro_f1"], 4), "val_weighted_f1": round(m["validation"]["weighted_f1"], 4), "val_allergen_recall": round(m["validation"]["allergen_class_recall"], 4), "median_ms_sample": round(m["cpu_latency"]["median_ms_per_sample"], 3)} for n,m in results.items()}}, indent=2))


if __name__ == "__main__":
    main()
