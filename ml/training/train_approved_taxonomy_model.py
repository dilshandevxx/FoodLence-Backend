"""Train an isolated LinearSVC baseline on Deemantha's approved taxonomy."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
from pathlib import Path

import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
SPLITS = DATA / "splits"
APPROVAL = ROOT / "review" / "taxonomy_freeze_approval.json"
APPROVED_CSV = ROOT / "review" / "taxonomy_freeze_review_approved.csv"
MODEL_OUT = ROOT / "ml" / "models" / "legacy" / "ingredient_classifier_116.joblib"
METRICS_OUT = ROOT / "ml" / "reports" / "taxonomy_116_metrics.json"
VERSION_OUT = ROOT / "ml" / "models" / "legacy" / "VERSION_116"
SEED = 5104


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def evaluate(model: Pipeline, rows: list[dict[str, str]], train_labels: set[str]) -> dict[str, object]:
    texts = [row["text"] for row in rows]
    truth = [row["label"] for row in rows]
    predictions = model.predict(texts)
    labels = sorted(set(truth))
    p, r, f, supports = precision_recall_fscore_support(
        truth, predictions, labels=labels, average=None, zero_division=0
    )
    p_macro, r_macro, f_macro, _ = precision_recall_fscore_support(
        truth, predictions, labels=labels, average="macro", zero_division=0
    )
    _, _, f_weighted, _ = precision_recall_fscore_support(
        truth, predictions, labels=labels, average="weighted", zero_division=0
    )
    _, _, f_micro, _ = precision_recall_fscore_support(
        truth, predictions, labels=labels, average="micro", zero_division=0
    )
    return {
        "rows": len(rows),
        "classes": len(labels),
        "accuracy": float(accuracy_score(truth, predictions)),
        "micro_f1": float(f_micro),
        "macro_f1": float(f_macro),
        "weighted_f1": float(f_weighted),
        "macro_precision": float(p_macro),
        "macro_recall": float(r_macro),
        "per_class": {
            label: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(supports[i])}
            for i, label in enumerate(labels)
        },
        "classes_absent_from_training": sorted(set(labels) - train_labels),
    }


def main() -> None:
    for output in (MODEL_OUT, METRICS_OUT, VERSION_OUT):
        if output.exists():
            raise FileExistsError(f"Refusing to overwrite {output}")
    approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
    if approval.get("status") != "approved_by_deemantha" or approval.get("confirmed_label_contract") != "kb.ingredients.slug":
        raise ValueError("Taxonomy approval or label contract is not confirmed")
    approved = set(approval["approved_slugs"])
    if len(approved) != 116 or approval.get("approved_class_count") != 116:
        raise ValueError("Expected exactly 116 approved slugs")
    approval_rows = read_csv(APPROVED_CSV)
    csv_approved = {
        row["slug"] for row in approval_rows
        if row.get("in_db_seed", "").lower() == "true" and row.get("approved_for_model", "").lower() == "true"
    }
    if csv_approved != approved:
        raise ValueError("Approved CSV does not match approval JSON")

    source_paths = {
        "train": SPLITS / "train.csv",
        "validation": SPLITS / "val.csv",
        "test": SPLITS / "test.csv",
    }
    source_rows = {name: read_csv(path) for name, path in source_paths.items()}
    def valid(rows: list[dict[str, str]]) -> list[dict[str, str]]:
        return [r for r in rows if r.get("annotation_status", "").casefold() == "reviewed" and r.get("text", "").strip() and r.get("label", "").strip()]
    reviewed_rows = {name: valid(rows) for name, rows in source_rows.items()}
    retained = {name: [r for r in rows if r["label"] in approved] for name, rows in reviewed_rows.items()}
    dropped = {name: len(reviewed_rows[name]) - len(retained[name]) for name in reviewed_rows}
    train_rows = retained["train"]
    if not train_rows:
        raise ValueError("No approved training rows")
    train_labels = {row["label"] for row in train_rows}
    invalid = train_labels - approved
    if invalid:
        raise ValueError(f"Unapproved training labels remain: {sorted(invalid)}")

    model = Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)),
        ("classifier", LinearSVC(random_state=SEED)),
    ])
    model.fit([r["text"] for r in train_rows], [r["label"] for r in train_rows])
    metrics = {
        "version": "0.2.0-taxonomy116-linearsvc",
        "taxonomy_approval": {
            "reviewer": approval["reviewer"],
            "review_date": approval["review_date"],
            "label_contract": approval["confirmed_label_contract"],
            "approved_class_count": len(approved),
            "approved_slug_sha256": hashlib.sha256("\n".join(sorted(approved)).encode()).hexdigest(),
        },
        "model": "Pipeline(TfidfVectorizer(analyzer=char_wb, ngram_range=(3,5), sublinear_tf=True), LinearSVC)",
        "random_seed": SEED,
        "runtime": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
        "inputs": {str(path.relative_to(ROOT)): sha256(path) for path in [APPROVED_CSV, APPROVAL, *source_paths.values()]},
        "source_split_rows": {name: len(rows) for name, rows in reviewed_rows.items()},
        "retained_approved_rows": {name: len(rows) for name, rows in retained.items()},
        "excluded_unapproved_rows": dropped,
        "classes": {
            "approved_taxonomy": len(approved),
            "trained": len(train_labels),
            "approved_without_training_examples": sorted(approved - train_labels),
        },
        "evaluation": {
            name: evaluate(model, retained[name], train_labels)
            for name in ("validation", "test")
        },
        "limitations": [
            "Existing splits were preserved; excluded-class rows were removed only in this model experiment.",
            "The test split is the existing internal holdout and may contain repeated ingredient phrases across source groups.",
            "Approved classes absent from training cannot be predicted by this fitted classifier.",
            "This versioned artifact does not replace the current backend artifact until integration is reviewed.",
        ],
    }
    joblib.dump({"pipeline": model, "classes": sorted(train_labels), "metadata": {"version": metrics["version"], "label_contract": "kb.ingredients.slug", "taxonomy_classes": sorted(approved)}}, MODEL_OUT)
    METRICS_OUT.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    VERSION_OUT.write_text(metrics["version"] + "\n", encoding="utf-8")
    print(json.dumps({"model": str(MODEL_OUT.relative_to(ROOT)), "metrics": str(METRICS_OUT.relative_to(ROOT)), "retained": metrics["retained_approved_rows"], "dropped": dropped, "trained_classes": len(train_labels), "approved_classes_without_training": len(approved - train_labels), "validation_macro_f1": metrics["evaluation"]["validation"]["macro_f1"], "test_macro_f1": metrics["evaluation"]["test"]["macro_f1"]}, indent=2))


if __name__ == "__main__":
    main()
