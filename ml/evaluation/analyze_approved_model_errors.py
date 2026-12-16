"""Validation error analysis and recall-focused, training-only model tuning."""
from __future__ import annotations

import csv
import hashlib
import json
import statistics
from collections import Counter
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
TRAIN = DATA / "splits" / "train.csv"
VAL = DATA / "splits" / "val.csv"
TEST = DATA / "splits" / "test.csv"
APPROVAL_JSON = ROOT / "review" / "taxonomy_freeze_approval.json"
APPROVAL_CSV = ROOT / "review" / "taxonomy_freeze_review_approved.csv"
ENTITY = DATA / "entities.csv"
PREVIOUS_METRICS = ROOT / "ml" / "reports" / "approved_model_comparison.json"
CALIBRATION_REPORT = ROOT / "ml" / "reports" / "taxonomy_116_calibration_metrics.json"
OUT_JSON = ROOT / "ml" / "reports" / "approved_model_error_analysis.json"
OUT_ERRORS = ROOT / "ml" / "reports" / "approved_model_validation_errors.csv"
TUNED_MODEL = ROOT / "ml" / "models" / "legacy" / "ingredient_classifier_116_recall_tuned.joblib"
SEED = 5104


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def clean(rows, approved):
    return [r for r in rows if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in approved and r.get("text", "").strip()]


def measure(model, rows, allergen_classes):
    y = [r["label"] for r in rows]
    pred = model.predict([r["text"] for r in rows])
    labels = sorted(set(y))
    pm, rm, fm, _ = precision_recall_fscore_support(y, pred, labels=labels, average="macro", zero_division=0)
    _, _, fw, _ = precision_recall_fscore_support(y, pred, labels=labels, average="weighted", zero_division=0)
    _, _, fi, _ = precision_recall_fscore_support(y, pred, labels=labels, average="micro", zero_division=0)
    _, recall, _, support = precision_recall_fscore_support(y, pred, labels=labels, average=None, zero_division=0)
    per_class = {c: {"recall": float(recall[i]), "support": int(support[i])} for i, c in enumerate(labels)}
    allergen_eval = sorted(set(labels) & allergen_classes)
    return {
        "rows": len(rows), "classes_in_truth": len(labels), "accuracy": float(accuracy_score(y, pred)),
        "macro_f1": float(fm), "weighted_f1": float(fw), "micro_f1": float(fi),
        "macro_precision": float(pm), "macro_recall": float(rm),
        "allergen_class_recall": sum(per_class[c]["recall"] for c in allergen_eval) / len(allergen_eval) if allergen_eval else None,
        "allergen_classes_evaluated": len(allergen_eval), "per_class": per_class,
        "predictions": pred.tolist() if hasattr(pred, "tolist") else list(pred),
    }


def model_for(class_weight):
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)),
        ("classifier", LinearSVC(C=1.0, class_weight=class_weight, random_state=SEED)),
    ])


def main():
    for path in (OUT_JSON, OUT_ERRORS, TUNED_MODEL):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    approval = json.loads(APPROVAL_JSON.read_text(encoding="utf-8"))
    if approval.get("status") != "approved_by_deemantha" or approval.get("confirmed_label_contract") != "kb.ingredients.slug":
        raise ValueError("Approved taxonomy unavailable")
    approved = set(approval["approved_slugs"])
    approved_csv = {r["slug"] for r in read_csv(APPROVAL_CSV) if r["in_db_seed"].lower() == "true" and r["approved_for_model"].lower() == "true"}
    if approved != approved_csv or len(approved) != 116:
        raise ValueError("Approval files do not agree")
    train = clean(read_csv(TRAIN), approved)
    val = clean(read_csv(VAL), approved)
    test = clean(read_csv(TEST), approved)
    y_train = [r["label"] for r in train]
    texts_train = [r["text"] for r in train]
    counts = Counter(y_train)
    entities = read_csv(ENTITY)
    allergens = {r["slug"] for r in entities if r.get("slug") in approved and (r.get("ingredient_type") == "allergen_source" or json.loads(r.get("allergen_groups") or "[]"))}
    prior = json.loads(PREVIOUS_METRICS.read_text(encoding="utf-8"))
    best_c = prior["models"]["LinearSVC"]["best_params"]["classifier__C"]
    classes = sorted(set(y_train))
    balanced = {c: len(train) / (len(classes) * counts[c]) for c in classes}
    sqrt_weights = {c: min(4.0, (max(counts.values()) / counts[c]) ** 0.5) for c in classes}
    allergen_boost = {c: balanced[c] * (1.5 if c in allergens else 1.0) for c in classes}
    variants = {
        "baseline": None,
        "balanced": "balanced",
        "sqrt_inverse_frequency_capped_4": sqrt_weights,
        "balanced_allergen_x1_5": allergen_boost,
    }
    results = {}
    fitted = {}
    for name, weights in variants.items():
        m = model_for(weights)
        m.set_params(classifier__C=best_c)
        m.fit(texts_train, y_train)
        validation = measure(m, val, allergens)
        results[name] = {"class_weight": "none" if weights is None else weights if isinstance(weights, str) else "custom class weights", "validation": {k: v for k, v in validation.items() if k != "predictions"}}
        fitted[name] = (m, validation)

    baseline = results["baseline"]["validation"]
    # Select by allergen recall while limiting macro-F1 loss to 0.02 vs baseline.
    eligible = [n for n in results if results[n]["validation"]["macro_f1"] >= baseline["macro_f1"] - 0.02]
    selected = max(eligible, key=lambda n: (results[n]["validation"]["allergen_class_recall"] or 0, results[n]["validation"]["macro_f1"]))
    selected_model, val_result = fitted[selected]
    val_pred = val_result["predictions"]
    mistakes = []
    for row, pred in zip(val, val_pred):
        if row["label"] != pred:
            mistakes.append({"sample_id": row.get("sample_id", ""), "source_id": row.get("source_id", ""), "text": row["text"], "expected_label": row["label"], "predicted_label": pred, "is_expected_allergen": row["label"] in allergens})
    val_confusions = Counter((r["expected_label"], r["predicted_label"]) for r in mistakes)
    per_class_val = val_result["per_class"]
    missed_allergen = sorted((c for c in per_class_val if c in allergens), key=lambda c: (per_class_val[c]["recall"], -per_class_val[c]["support"]))
    train_low_support = sorted((c for c, n in counts.items() if n < 5), key=lambda c: counts[c])

    # The held-out test is consulted once, only after validation-based selection.
    test_result = measure(selected_model, test, allergens)
    test_predictions = test_result.pop("predictions")
    fallback_info = json.loads(CALIBRATION_REPORT.read_text(encoding="utf-8"))["taxonomy"]
    inputs = [APPROVAL_JSON, APPROVAL_CSV, TRAIN, VAL, TEST, ENTITY, PREVIOUS_METRICS]
    report = {
        "taxonomy": {"approved_classes": len(approved), "label_contract": "kb.ingredients.slug"},
        "training": {"rows": len(train), "classes": len(counts), "source_groups": len({r["source_id"] for r in train}), "train_counts_under_5": {c: counts[c] for c in train_low_support}, "linear_svc_c_from_grouped_cv": best_c},
        "tuning": {"criterion": "maximize validation allergen-class recall among candidates whose macro-F1 is within 0.02 of baseline", "candidates": results, "selected": selected},
        "selected_validation": {k: v for k, v in val_result.items() if k != "predictions"},
        "validation_errors": {"count": len(mistakes), "expected_allergen_errors": sum(m["is_expected_allergen"] for m in mistakes), "top_confusions": [{"expected": a, "predicted": b, "count": n} for (a, b), n in val_confusions.most_common(30)], "lowest_recall_allergen_classes": [{"slug": c, **per_class_val[c]} for c in missed_allergen[:30]]},
        "heldout_test_once_after_selection": test_result,
        "test_macro_f1_target_0_85_met": test_result["macro_f1"] >= 0.85,
        "calibrated_model_scope": {"calibrated_classes": fallback_info["calibrated_classes"], "knowledge_base_fallback_required_classes": fallback_info["fallback_required_classes"], "full_model_predicts_all_approved_classes": len(selected_model.classes_) == len(approved)},
        "hard_cases_csv": str(OUT_ERRORS.relative_to(ROOT)),
        "input_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in inputs},
        "limitations": ["Validation was used to compare the specified class-weight strategies; these results are tuning estimates.", "The test split was evaluated only once after selecting the candidate and was not used for tuning.", "Existing split construction is source_id-aware but can still place repeated ingredient phrases from different sources across splits.", "The 79 classes without calibrated probability support remain knowledge-base fallback classes in the calibrated backend path."],
    }
    with OUT_ERRORS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["sample_id", "source_id", "text", "expected_label", "predicted_label", "is_expected_allergen"])
        writer.writeheader(); writer.writerows(mistakes)
    joblib.dump({"pipeline": selected_model, "classes": sorted(selected_model.classes_), "metadata": {"version": "0.2.1-taxonomy116-recall-tuned-linearsvc", "label_contract": "kb.ingredients.slug", "taxonomy_classes": sorted(approved), "class_weight_strategy": selected, "trained_classes": sorted(selected_model.classes_)}}, TUNED_MODEL)
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"selected": selected, "validation": {"macro_f1": val_result["macro_f1"], "allergen_recall": val_result["allergen_class_recall"], "weighted_f1": val_result["weighted_f1"], "errors": len(mistakes)}, "test": {"macro_f1": test_result["macro_f1"], "allergen_recall": test_result["allergen_class_recall"], "weighted_f1": test_result["weighted_f1"], "target_met": test_result["macro_f1"] >= 0.85}, "tuned_model": str(TUNED_MODEL.relative_to(ROOT)), "report": str(OUT_JSON.relative_to(ROOT)), "errors_csv": str(OUT_ERRORS.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    main()
