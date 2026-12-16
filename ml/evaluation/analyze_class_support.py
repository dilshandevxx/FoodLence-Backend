"""Summarize reviewed train/test support and model-only errors by approved class."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parents[2]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_report(model_path: Path, train_path: Path, test_path: Path, entities_path: Path, output_dir: Path) -> dict:
    outputs = [output_dir / "per_class_support_error_analysis.csv", output_dir / "per_class_support_error_analysis.md"]
    if any(path.exists() for path in outputs):
        raise FileExistsError("Refusing to overwrite an existing class support report")

    bundle = joblib.load(model_path)
    pipeline = bundle["pipeline"]
    approved = list(bundle["metadata"]["taxonomy_classes"])
    model_classes = {str(label) for label in pipeline.classes_}
    train = [r for r in read_csv(train_path) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in set(approved) and r.get("text", "").strip()]
    test = [r for r in read_csv(test_path) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in set(approved) and r.get("text", "").strip()]
    predictions = [str(value) for value in pipeline.predict([row["text"] for row in test])]
    test_support = Counter(row["label"] for row in test)
    train_support = Counter(row["label"] for row in train)
    errors: dict[str, list[str]] = {}
    for row, predicted in zip(test, predictions):
        if row["label"] != predicted:
            errors.setdefault(row["label"], []).append(predicted)

    entity_by_slug = {row["slug"]: row for row in read_csv(entities_path)}
    rows = []
    for slug in sorted(approved):
        entity = entity_by_slug.get(slug, {})
        support = test_support[slug]
        incorrect = errors.get(slug, [])
        common = Counter(incorrect).most_common(3)
        rows.append({
            "slug": slug,
            "canonical_name": entity.get("canonical_name", ""),
            "is_allergen_class": str(entity.get("ingredient_type") == "allergen_source" or bool(json.loads(entity.get("allergen_groups") or "[]"))).lower(),
            "train_support": train_support[slug],
            "test_support": support,
            "in_model_output_classes": str(slug in model_classes).lower(),
            "test_errors": len(incorrect),
            "test_recall": round((support - len(incorrect)) / support, 6) if support else "",
            "top_wrong_predictions": json.dumps([{"slug": p, "count": n} for p, n in common], ensure_ascii=False),
            "support_note": "no reviewed training examples" if train_support[slug] == 0 else "single reviewed training example" if train_support[slug] == 1 else "low support (<5 reviewed training examples)" if train_support[slug] < 5 else "",
        })

    output_dir.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    with outputs[0].open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    absent_model = [row for row in rows if row["in_model_output_classes"] == "false"]
    no_train = [row for row in rows if row["train_support"] == 0]
    low_train = [row for row in rows if 0 < row["train_support"] < 5]
    supported = [row for row in rows if row["test_support"]]
    report = [
        "# Model 0.3.1 Per-Class Support and Error Analysis", "",
        f"- Artifact: `{model_path.relative_to(ROOT)}` ({bundle['metadata']['version']})",
        f"- Reviewed train rows in approved taxonomy: {len(train)}",
        f"- Reviewed test rows in approved taxonomy: {len(test)} across {len(supported)} represented classes",
        f"- Approved classes: {len(approved)}; classes in model output: {len(model_classes)}",
        f"- Test rows whose true class is outside the model output set: {sum(test_support[r['slug']] for r in absent_model)}",
        f"- Classes with no reviewed training rows: {len(no_train)}; classes with 1–4 reviewed training rows: {len(low_train)}",
        "", "## Interpretation", "",
        "This table evaluates model-only argmax predictions. Classes outside the model output set cannot be predicted by this artifact and therefore count as errors when present in test. KB matching and fallback are not included.",
        "Support labels are triage markers only; they do not establish that more examples alone will fix a class. Keep products/source groups separated and add only reviewed labels to training data.",
        "", "## Lowest-support and out-of-scope classes", "",
    ]
    report.extend([f"- `{row['slug']}`: train={row['train_support']}, test={row['test_support']}, model_output={row['in_model_output_classes']}, errors={row['test_errors']}" for row in rows if row["train_support"] < 5 or row["in_model_output_classes"] == "false"])
    report.extend(["", "Full per-class counts, recall, and common wrong predictions are in `per_class_support_error_analysis.csv`.", ""])
    outputs[1].write_text("\n".join(report), encoding="utf-8")
    return {"train_rows": len(train), "test_rows": len(test), "approved_classes": len(approved), "model_output_classes": len(model_classes), "test_rows_true_class_outside_model": sum(test_support[r["slug"]] for r in absent_model), "classes_without_train_support": len(no_train), "classes_with_train_support_1_to_4": len(low_train), "outputs": [str(p.relative_to(ROOT)) for p in outputs]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "ml/models/legacy/ingredient_classifier_116_recall_calibrated.joblib")
    parser.add_argument("--train", type=Path, default=ROOT / "ml/data/splits/train.csv")
    parser.add_argument("--test", type=Path, default=ROOT / "ml/data/splits/test.csv")
    parser.add_argument("--entities", type=Path, default=ROOT / "ml/data/entities.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "ml/reports/final_0_3_1")
    args = parser.parse_args()
    print(json.dumps(write_report(args.model.resolve(), args.train.resolve(), args.test.resolve(), args.entities.resolve(), args.output_dir.resolve()), indent=2))


if __name__ == "__main__":
    main()
