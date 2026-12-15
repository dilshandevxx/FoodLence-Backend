"""Explain low-recall and unmatched cases from the read-only hybrid test evaluation."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from sklearn.metrics import precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings
from app.db.session import SessionLocal
from app.knowledge_base.allergen_engine import get_analyzer


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def run(test_path: Path, output_dir: Path) -> dict:
    if not settings.ML_ENABLED:
        raise RuntimeError("ML_ENABLED must be true to analyze the hybrid pipeline")
    errors_path = output_dir / "hybrid_error_cases.csv"
    classes_path = output_dir / "hybrid_low_recall_classes.csv"
    report_path = output_dir / "hybrid_error_analysis.md"
    if any(path.exists() for path in (errors_path, classes_path, report_path)):
        raise FileExistsError(f"Refusing to overwrite error analysis in {output_dir}")

    source = [r for r in read_csv(test_path) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label", "").strip() and r.get("text", "").strip()]
    analyzer = get_analyzer()
    cases: list[dict] = []
    y_true: list[str] = []
    y_pred: list[str] = []
    with SessionLocal() as db:
        for row in source:
            result = analyzer.analyze(db, row["text"])
            if len(result.segments) != 1:
                cases.append({"sample_id": row.get("sample_id", ""), "source_id": row.get("source_id", ""), "observed_text": row["text"], "gold_slug": row["label"], "predicted_slug": "", "match_method": "multi_segment" if result.segments else "no_segment", "match_score": "", "is_low_confidence": result.is_low_confidence, "case_type": "multi_segment_excluded" if result.segments else "no_segment"})
                continue
            matches = result.segments[0].matches
            if matches:
                match = matches[0]
                predicted, method, score = match.slug, match.match_method, match.match_score
            else:
                predicted, method, score = "__UNMATCHED__", "unmatched", ""
            correct = predicted == row["label"]
            case_type = "correct_low_confidence" if correct and result.is_low_confidence else "correct" if correct else "unmatched" if method == "unmatched" else "wrong_prediction"
            cases.append({"sample_id": row.get("sample_id", ""), "source_id": row.get("source_id", ""), "observed_text": row["text"], "gold_slug": row["label"], "predicted_slug": predicted, "match_method": method, "match_score": score, "is_low_confidence": result.is_low_confidence, "case_type": case_type})
            y_true.append(row["label"])
            y_pred.append(predicted)
        db.rollback()

    labels = sorted(set(y_true))
    precision, recall, f1, support = precision_recall_fscore_support(y_true, y_pred, labels=labels, average=None, zero_division=0)
    class_rows = [{"slug": label, "support": int(support[i]), "precision": float(precision[i]), "recall": float(recall[i]), "f1": float(f1[i]), "errors": int(support[i] - sum(1 for a,b in zip(y_true,y_pred) if a == label and b == label))} for i, label in enumerate(labels)]
    class_rows.sort(key=lambda r: (r["recall"], -r["support"], r["slug"]))
    error_rows = [row for row in cases if row["case_type"] != "correct"]
    miss_counts = Counter((r["observed_text"], r["gold_slug"], r["predicted_slug"], r["match_method"]) for r in cases if r["case_type"] in {"unmatched", "wrong_prediction"})
    method_errors = Counter(r["match_method"] for r in cases if r["case_type"] in {"unmatched", "wrong_prediction"})
    issue_counts = Counter(r["case_type"] for r in cases)
    output_dir.mkdir(parents=True, exist_ok=True)
    with errors_path.open("w", encoding="utf-8", newline="") as stream:
        fields = ["sample_id", "source_id", "observed_text", "gold_slug", "predicted_slug", "match_method", "match_score", "is_low_confidence", "case_type"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(error_rows)
    with classes_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(class_rows[0]))
        writer.writeheader()
        writer.writerows(class_rows)

    top_misses = miss_counts.most_common(30)
    lines = [
        "# Hybrid error analysis", "",
        f"- Reviewed input rows: {len(source)}; one-segment evaluated rows: {len(y_true)}; multi/no-segment excluded: {len(source)-len(y_true)}",
        f"- Case counts: `{json.dumps(dict(issue_counts), sort_keys=True)}`",
        f"- Wrong/unmatched match methods: `{json.dumps(dict(method_errors), sort_keys=True)}`",
        "", "## Lowest-recall classes", "",
        "Priority ordering is descriptive (lowest recall first), not a claim that a class is inherently difficult. Review the phrases and gold labels before changing the taxonomy or matcher.", "",
    ]
    lines.extend([f"- `{r['slug']}`: recall {r['recall']:.3f}, support {r['support']}, errors {r['errors']}" for r in class_rows[:25]])
    lines += ["", "## Most frequent unmatched or incorrect phrases", ""]
    lines.extend([f"- `{phrase}` (gold `{gold}` → predicted `{pred}`; method `{method}`): {count}" for (phrase, gold, pred, method), count in top_misses] or ["- None."])
    lines += ["", "## Limitations", "", "- These cases come from the previously reused internal test split, which has normalized phrase overlap across source groups.", "- Multi-segment phrases are listed in the error CSV but excluded from per-class metrics because their single gold label cannot be compared unambiguously to several analyzer outputs.", "- Do not add aliases or change labels solely to improve these results; verify candidate identity and evidence first.", "", "See `hybrid_error_cases.csv` for individual rows and `hybrid_low_recall_classes.csv` for every evaluated class.", ""]
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return {"input_rows": len(source), "evaluated_rows": len(y_true), "excluded_multi_or_no_segment": len(source)-len(y_true), "case_counts": dict(issue_counts), "error_match_methods": dict(method_errors), "lowest_recall_classes": class_rows[:8], "outputs": [errors_path.name, classes_path.name, report_path.name]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", type=Path, default=ROOT / "ml/data/splits/test.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "ml/reports/hybrid_pipeline_evaluation")
    args = parser.parse_args()
    print(json.dumps(run(args.test.resolve(), args.output_dir.resolve()), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
