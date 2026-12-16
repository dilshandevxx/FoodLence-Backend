"""Compare two ingredient classifiers on their shared, closed-set label scope."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import statistics
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[2]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scores_for(bundle: dict, texts: list[str], allowed: set[str]):
    model = bundle["pipeline"]
    labels = [str(c) for c in model.classes_]
    if hasattr(model, "predict_proba"):
        score_matrix = np.asarray(model.predict_proba(texts))
        score_kind = "probability"
    else:
        score_matrix = np.asarray(model.decision_function(texts))
        if score_matrix.ndim == 1:
            score_matrix = np.column_stack([-score_matrix, score_matrix])
        score_kind = "decision_function score (not a probability)"
    indices = [i for i, label in enumerate(labels) if label in allowed]
    if not indices:
        raise ValueError("Model has no output classes in the shared scope")
    selected = score_matrix[:, indices]
    selected_labels = [labels[i] for i in indices]
    pred = [selected_labels[int(i)] for i in selected.argmax(axis=1)]
    return pred, score_kind


def evaluate(bundle: dict, name: str, rows: list[dict[str, str]], labels: list[str], allergen_labels: set[str]) -> tuple[dict, list[dict]]:
    y_true = [r["label"] for r in rows]
    texts = [r["text"] for r in rows]
    pred, score_kind = scores_for(bundle, texts, set(labels))
    p, recall, f1, support = precision_recall_fscore_support(y_true, pred, labels=labels, average=None, zero_division=0)
    pm, rm, fm, _ = precision_recall_fscore_support(y_true, pred, labels=labels, average="macro", zero_division=0)
    _, _, fw, _ = precision_recall_fscore_support(y_true, pred, labels=labels, average="weighted", zero_division=0)
    _, _, micro, _ = precision_recall_fscore_support(y_true, pred, labels=labels, average="micro", zero_division=0)
    class_rows = []
    for i, label in enumerate(labels):
        class_rows.append({"model": name, "slug": label, "test_support": int(support[i]), "precision": float(p[i]), "recall": float(recall[i]), "f1": float(f1[i]), "is_allergen_class": label in allergen_labels})
    allergen_present = [i for i, label in enumerate(labels) if label in allergen_labels and support[i] > 0]
    start = time.perf_counter()
    for _ in range(3):
        scores_for(bundle, texts, set(labels))
    elapsed_ms_per_phrase = (time.perf_counter() - start) * 1000 / (3 * len(texts))
    return ({
        "version": bundle["metadata"].get("version"),
        "artifact": bundle["metadata"].get("artifact", ""),
        "model_output_class_count": len(bundle["pipeline"].classes_),
        "score_source": score_kind,
        "accuracy": float(accuracy_score(y_true, pred)),
        "macro_f1": float(fm),
        "weighted_f1": float(fw),
        "micro_f1": float(micro),
        "macro_precision": float(pm),
        "macro_recall": float(rm),
        "allergen_class_recall": float(np.mean([recall[i] for i in allergen_present])) if allergen_present else None,
        "allergen_classes_evaluated": len(allergen_present),
        "incorrect_rows": sum(a != b for a, b in zip(y_true, pred)),
        "latency_median_ms_per_phrase_approx": elapsed_ms_per_phrase,
        "per_class": class_rows,
    }, class_rows)


def run(old_path: Path, new_path: Path, test_path: Path, entities_path: Path, output_dir: Path) -> dict:
    out_json = output_dir / "common_37_model_comparison.json"
    out_md = output_dir / "common_37_model_comparison.md"
    out_csv = output_dir / "common_37_per_class_metrics.csv"
    if any(p.exists() for p in (out_json, out_md, out_csv)):
        raise FileExistsError(f"Refusing to overwrite comparison outputs in {output_dir}")
    old, new = joblib.load(old_path), joblib.load(new_path)
    common = sorted(set(old["pipeline"].classes_) & set(new["pipeline"].classes_))
    if not common:
        raise ValueError("The artifacts have no common output classes")
    rows = [r for r in read_csv(test_path) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in set(common) and r.get("text", "").strip()]
    if not rows:
        raise ValueError("No reviewed test rows occur in the shared class scope")
    entities = {r["slug"]: r for r in read_csv(entities_path)}
    allergens = {slug for slug in common if entities.get(slug, {}).get("ingredient_type") == "allergen_source" or bool(json.loads(entities.get(slug, {}).get("allergen_groups") or "[]"))}
    old_metrics, old_rows = evaluate(old, "0.2.1", rows, common, allergens)
    new_metrics, new_rows = evaluate(new, "0.3.1", rows, common, allergens)
    report = {
        "purpose": "Closed-set model-only comparison on the intersection of both artifacts' output classes.",
        "test_split": str(test_path.relative_to(ROOT)),
        "test_rows": len(rows),
        "common_class_count": len(common),
        "common_classes": common,
        "allergen_classes_in_scope": sorted(allergens),
        "models": {"0.2.1": old_metrics, "0.3.1": new_metrics},
        "artifact_hashes": {str(old_path.relative_to(ROOT)): sha256(old_path), str(new_path.relative_to(ROOT)): sha256(new_path), str(test_path.relative_to(ROOT)): sha256(test_path)},
        "limitations": [
            "Only test rows whose true labels are in both artifacts' shared class set are included.",
            "Both models are restricted to selecting one of the shared classes; this is a closed-set comparison and does not measure unknown-class rejection.",
            "The 0.2.1 LinearSVC uses decision_function scores, not calibrated probabilities; confidence and threshold behavior are not compared.",
            "This is model-only and does not include deterministic database matches, KB fallback, or allergen resolution.",
            "The existing internal test split has been repeatedly evaluated and contains normalized phrase overlap across source groups; it is not a pristine independent benchmark."
        ]
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with out_csv.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["model", "slug", "test_support", "precision", "recall", "f1", "is_allergen_class"])
        writer.writeheader()
        writer.writerows(old_rows + new_rows)
    md = ["# Shared-class model comparison", "", f"- Test rows: {len(rows)}", f"- Shared classes: {len(common)}", "", "| Model | Accuracy | Macro-F1 | Weighted-F1 | Macro precision | Macro recall | Allergen recall | Errors | Approx. ms/phrase |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, m in (("0.2.1", old_metrics), ("0.3.1", new_metrics)):
        md.append(f"| {name} | {m['accuracy']:.4f} | {m['macro_f1']:.4f} | {m['weighted_f1']:.4f} | {m['macro_precision']:.4f} | {m['macro_recall']:.4f} | {m['allergen_class_recall']:.4f} | {m['incorrect_rows']} | {m['latency_median_ms_per_phrase_approx']:.4f} |")
    md += ["", "## Scope notes", "", *[f"- {item}" for item in report["limitations"]], "", "Per-class results are in `common_37_per_class_metrics.csv`.", ""]
    out_md.write_text("\n".join(md), encoding="utf-8")
    return {"test_rows": len(rows), "common_classes": len(common), "0.2.1_macro_f1": old_metrics["macro_f1"], "0.3.1_macro_f1": new_metrics["macro_f1"], "0.2.1_allergen_recall": old_metrics["allergen_class_recall"], "0.3.1_allergen_recall": new_metrics["allergen_class_recall"], "outputs": [str(p.relative_to(ROOT)) for p in (out_json, out_md, out_csv)]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-model", type=Path, default=ROOT / "ml/models/legacy/ingredient_classifier_116_recall_tuned.joblib")
    parser.add_argument("--new-model", type=Path, default=ROOT / "ml/models/legacy/ingredient_classifier_116_recall_calibrated.joblib")
    parser.add_argument("--test", type=Path, default=ROOT / "ml/data/splits/test.csv")
    parser.add_argument("--entities", type=Path, default=ROOT / "ml/data/entities.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "ml/reports/common_37_model_comparison")
    args = parser.parse_args()
    paths = [args.old_model.resolve(), args.new_model.resolve(), args.test.resolve(), args.entities.resolve()]
    print(json.dumps(run(*paths, args.output_dir.resolve()), indent=2))


if __name__ == "__main__":
    main()
