"""Read-only evaluation of the configured ML + knowledge-base analyzer on reviewed rows."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from sklearn.metrics import accuracy_score, precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings
from app.db.session import SessionLocal
from app.knowledge_base.allergen_engine import get_analyzer

def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(test_path: Path, entities_path: Path, output_dir: Path) -> dict:
    if not settings.ML_ENABLED:
        raise RuntimeError("ML_ENABLED is false; run this evaluator in the configured ML-enabled backend environment")
    out_json = output_dir / "hybrid_pipeline_evaluation.json"
    out_md = output_dir / "hybrid_pipeline_evaluation.md"
    out_csv = output_dir / "hybrid_per_class_metrics.csv"
    if any(path.exists() for path in (out_json, out_md, out_csv)):
        raise FileExistsError(f"Refusing to overwrite evaluation outputs in {output_dir}")

    rows = [r for r in read_csv(test_path) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label", "").strip() and r.get("text", "").strip()]
    entities = {r["slug"]: r for r in read_csv(entities_path)}
    observed_classes = sorted({r["label"].strip() for r in rows})
    allergen_classes = {slug for slug in observed_classes if entities.get(slug, {}).get("ingredient_type") == "allergen_source" or bool(json.loads(entities.get(slug, {}).get("allergen_groups") or "[]"))}
    analyzer = get_analyzer()
    predictions: list[str] = []
    evaluated_rows: list[dict[str, str]] = []
    methods: Counter[str] = Counter()
    modes: Counter[str] = Counter()
    model_versions: Counter[str] = Counter()
    low_confidence = 0
    multiple_segments = 0
    empty_segment = 0

    # Session is used only for SELECT statements issued by the analyzer.
    with SessionLocal() as db:
        for row in rows:
            result = analyzer.analyze(db, row["text"])
            modes[result.engine_mode] += 1
            if result.ml_model_version:
                model_versions[result.ml_model_version] += 1
            low_confidence += int(result.is_low_confidence)
            if not result.segments:
                empty_segment += 1
                methods["unmatched"] += 1
                predictions.append("__UNMATCHED__")
                evaluated_rows.append(row)
                continue
            if len(result.segments) != 1:
                multiple_segments += 1
                continue
            matches = result.segments[0].matches
            if not matches:
                methods["unmatched"] += 1
                predictions.append("__UNMATCHED__")
            else:
                match = matches[0]
                methods[match.match_method] += 1
                predictions.append(match.slug)
            evaluated_rows.append(row)
        db.rollback()

    if not evaluated_rows:
        raise RuntimeError("No one-segment reviewed examples were evaluable")
    y_true = [r["label"].strip() for r in evaluated_rows]
    labels = sorted(set(y_true))
    p, recall, f1, support = precision_recall_fscore_support(y_true, predictions, labels=labels, average=None, zero_division=0)
    pm, rm, fm, _ = precision_recall_fscore_support(y_true, predictions, labels=labels, average="macro", zero_division=0)
    _, _, fw, _ = precision_recall_fscore_support(y_true, predictions, labels=labels, average="weighted", zero_division=0)
    # Include unmatched and unexpected predicted labels in the micro denominator.
    _, _, micro, _ = precision_recall_fscore_support(y_true, predictions, average="micro", zero_division=0)
    allergen_indices = [i for i, label in enumerate(labels) if label in allergen_classes and support[i] > 0]
    class_rows = [{"slug": label, "test_support": int(support[i]), "precision": float(p[i]), "recall": float(recall[i]), "f1": float(f1[i]), "is_allergen_class": label in allergen_classes} for i, label in enumerate(labels)]
    output_dir.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(class_rows[0]))
        writer.writeheader()
        writer.writerows(class_rows)
    report = {
        "evaluation_mode": "configured ML hybrid analyzer with read-only KB access; one gold label per OCR mention",
        "engine_mode_counts": dict(modes),
        "ml_model_versions": dict(model_versions),
        "test_file": str(test_path.relative_to(ROOT)),
        "test_sha256": digest(test_path),
        "input_reviewed_rows": len(rows),
        "evaluated_single_segment_rows": len(evaluated_rows),
        "excluded_multi_segment_rows": multiple_segments,
        "empty_segment_rows": empty_segment,
        "class_count": len(labels),
        "match_method_counts": dict(methods),
        "low_confidence_rows": low_confidence,
        "metrics": {
            "accuracy": float(accuracy_score(y_true, predictions)),
            "macro_f1": float(fm), "weighted_f1": float(fw), "micro_f1": float(micro),
            "macro_precision": float(pm), "macro_recall": float(rm),
            "allergen_class_recall": float(sum(recall[i] for i in allergen_indices) / len(allergen_indices)) if allergen_indices else None,
            "allergen_classes_evaluated": len(allergen_indices),
            "per_class": class_rows,
        },
        "limitations": [
            "The test split has been reused for model development and is not an independent final benchmark.",
            "Normalized ingredient phrases overlap between source groups and can inflate performance on unseen products.",
            "Only one-segment rows can be compared unambiguously to the row-level gold label; multi-segment rows are excluded and counted.",
            "The database snapshot is the local seed state; results depend on its contents.",
            "This is a text-only hybrid analyzer evaluation; OCR image recognition quality is not measured.",
        ],
        "source_sha256": {str(test_path.relative_to(ROOT)): digest(test_path), str(entities_path.relative_to(ROOT)): digest(entities_path)},
    }
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# Hybrid ML + knowledge-base evaluation", "", f"- Rows evaluated: {len(evaluated_rows)} / {len(rows)} reviewed rows", f"- Classes: {len(labels)}", f"- Engine modes: `{json.dumps(dict(modes), sort_keys=True)}`", f"- Match methods: `{json.dumps(dict(methods), sort_keys=True)}`", f"- Accuracy: {report['metrics']['accuracy']:.4f}", f"- Macro-F1: {fm:.4f}; weighted-F1: {fw:.4f}; allergen-class recall: {report['metrics']['allergen_class_recall']:.4f}", f"- Low-confidence rows: {low_confidence}; multi-segment rows excluded: {multiple_segments}", "", "## Limitations", "", *[f"- {item}" for item in report["limitations"]], "", "Per-class results are in `hybrid_per_class_metrics.csv`.", ""]
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return {"input_rows": len(rows), "evaluated_rows": len(evaluated_rows), "excluded_multi_segment_rows": multiple_segments, "engine_modes": dict(modes), "match_methods": dict(methods), "metrics": {k: v for k, v in report["metrics"].items() if k != "per_class"}, "outputs": [str(p.relative_to(ROOT)) for p in (out_json, out_md, out_csv)]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", type=Path, default=ROOT / "ml/data/splits/test.csv")
    parser.add_argument("--entities", type=Path, default=ROOT / "ml/data/entities.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "ml/reports/hybrid_pipeline_evaluation")
    args = parser.parse_args()
    print(json.dumps(run(args.test.resolve(), args.entities.resolve(), args.output_dir.resolve()), indent=2))


if __name__ == "__main__":
    main()
