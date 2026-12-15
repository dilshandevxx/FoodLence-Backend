"""Generate final recall-tuned model metrics, class report, and confusion image."""
from __future__ import annotations

import csv
import argparse
import hashlib
import json
import platform
import statistics
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
MODEL = ROOT / "ml" / "models" / "ingredient_classifier_116_recall_tuned.joblib"
TEST = DATA / "splits" / "test.csv"
ENTITY = DATA / "entities.csv"
REPORT_JSON = ROOT / "ml" / "reports" / "final_evaluation_report.json"
REPORT_MD = ROOT / "ml" / "reports" / "final_evaluation_report.md"
MATRIX_PNG = ROOT / "ml" / "reports" / "confusion_matrix.png"
CLASS_INDEX_CSV = ROOT / "ml" / "reports" / "confusion_matrix_class_index.csv"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def draw_confusion(matrix: np.ndarray, labels: list[str], path: Path) -> None:
    # Use indexed axes so the 116-class matrix remains legible; the companion CSV maps indices to slugs.
    margin_left, margin_top, cell = 92, 90, 9
    plot = len(labels) * cell
    width, height = margin_left + plot + 35, margin_top + plot + 90
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.text((margin_left, 18), "FoodLence approved 116-class confusion matrix", fill="black", font=font)
    draw.text((margin_left, 36), "Rows = true class; columns = predicted class; index-to-slug map in companion CSV", fill="black", font=font)
    maximum = max(1, int(matrix.max()))
    for row in range(len(labels)):
        for col in range(len(labels)):
            value = int(matrix[row, col])
            intensity = int(255 - 210 * (value / maximum))
            color = (intensity, min(255, intensity + 25), 255)
            x0 = margin_left + col * cell
            y0 = margin_top + row * cell
            draw.rectangle((x0, y0, x0 + cell - 1, y0 + cell - 1), fill=color)
    draw.rectangle((margin_left, margin_top, margin_left + plot, margin_top + plot), outline=(60, 60, 60), width=1)
    for idx in range(0, len(labels), 10):
        x = margin_left + idx * cell
        y = margin_top + idx * cell
        draw.text((x, margin_top + plot + 5), str(idx), fill="black", font=font)
        draw.text((25, y), str(idx), fill="black", font=font)
    draw.text((margin_left + plot // 2 - 42, height - 25), "Predicted class index", fill="black", font=font)
    draw.text((6, margin_top + plot // 2), "True class index", fill="black", font=font)
    image.save(path, format="PNG", optimize=True)


def main(model_path: Path = MODEL, output_dir: Path = REPORT_JSON.parent) -> None:
    model_path = model_path.resolve()
    output_dir = output_dir.resolve()
    report_json = output_dir / "final_evaluation_report.json"
    report_md = output_dir / "final_evaluation_report.md"
    matrix_png = output_dir / "confusion_matrix.png"
    class_index_csv = output_dir / "confusion_matrix_class_index.csv"
    outputs = (report_json, report_md, matrix_png, class_index_csv)
    for p in outputs:
        if p.exists():
            raise FileExistsError(f"Refusing to overwrite {p}")
    output_dir.mkdir(parents=True, exist_ok=True)
    bundle = joblib.load(model_path)
    model = bundle["pipeline"]
    approved = list(bundle["metadata"]["taxonomy_classes"])
    rows = [r for r in read_csv(TEST) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in set(approved) and r.get("text", "").strip()]
    y_true = [r["label"] for r in rows]
    texts = [r["text"] for r in rows]
    y_pred = [str(x) for x in model.predict(texts)]
    observed_labels = sorted(set(y_true))
    p, r, f, support = precision_recall_fscore_support(y_true, y_pred, labels=observed_labels, average=None, zero_division=0)
    pm, rm, fm, _ = precision_recall_fscore_support(y_true, y_pred, labels=observed_labels, average="macro", zero_division=0)
    _, _, fw, _ = precision_recall_fscore_support(y_true, y_pred, labels=observed_labels, average="weighted", zero_division=0)
    _, _, fi, _ = precision_recall_fscore_support(y_true, y_pred, labels=observed_labels, average="micro", zero_division=0)
    allergen_labels = {r["slug"] for r in read_csv(ENTITY) if r.get("slug") in set(approved) and (r.get("ingredient_type") == "allergen_source" or json.loads(r.get("allergen_groups") or "[]"))}
    allergen_eval = sorted(set(observed_labels) & allergen_labels)
    per_class = {label: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(support[i]), "is_allergen_class": label in allergen_labels} for i, label in enumerate(observed_labels)}
    labels = sorted(set(approved))
    matrix = confusion_matrix(y_true, y_pred, labels=labels)
    errors = [(row["text"], row["label"], pred) for row, pred in zip(rows, y_pred) if row["label"] != pred]
    confusion_pairs = Counter((expected, predicted) for _, expected, predicted in errors)

    # Warm-up, then time one-text-at-a-time calls to estimate CPU request latency.
    model.predict(texts[:1])
    timings = []
    for text in texts:
        start = time.perf_counter()
        model.predict([text])
        timings.append((time.perf_counter() - start) * 1000)
    timing_sorted = sorted(timings)
    p95 = timing_sorted[min(len(timing_sorted) - 1, int(0.95 * len(timing_sorted)))]
    report = {
        "model_version": bundle["metadata"]["version"], "model_artifact": str(model_path.relative_to(ROOT)),
        "taxonomy": {"approved_class_count": len(approved), "model_output_class_count": len(model.classes_), "label_contract": bundle["metadata"]["label_contract"]},
        "evaluation": {"mode": "model-only argmax; no confidence rejection or KB fallback", "split": "existing held-out test split", "rows": len(rows), "represented_classes": len(observed_labels), "approved_classes_absent_from_test": sorted(set(approved) - set(observed_labels)), "test_classes_absent_from_model": sorted(set(observed_labels) - set(model.classes_)), "accuracy": float(accuracy_score(y_true, y_pred)), "micro_f1": float(fi), "macro_f1_over_test_classes": float(fm), "weighted_f1": float(fw), "macro_precision": float(pm), "macro_recall": float(rm), "allergen_class_recall": float(np.mean([per_class[c]["recall"] for c in allergen_eval])) if allergen_eval else None, "allergen_classes_evaluated": len(allergen_eval), "per_class": per_class, "misclassified_rows": len(errors), "top_confusion_pairs": [{"true": a, "predicted": b, "count": n} for (a, b), n in confusion_pairs.most_common(30)]},
        "cpu_latency": {"method": "single phrase model.predict, warmed up, local CPU", "samples": len(timings), "median_ms": statistics.median(timings), "p95_ms": p95, "max_ms": max(timings), "target_under_50ms_p95_met": p95 < 50, "environment": platform.platform()},
        "artifacts": {"confusion_matrix_png": str(matrix_png.relative_to(ROOT)), "class_index_csv": str(class_index_csv.relative_to(ROOT))},
        "data_hashes": {str(p.relative_to(ROOT)): sha256(p) for p in (model_path, TEST, ENTITY)},
        "test_set_caveats": ["The test split was evaluated in earlier project experiments and should not be treated as a pristine final benchmark.", "Normalized ingredient phrases can repeat across different source_id groups in the existing split, so results may overestimate performance on new products.", "This is an internal OCR holdout, not an independent external product-label evaluation."],
        "error_discussion": [f"{a} was confused with {b} in {n} test rows." for (a, b), n in confusion_pairs.most_common(10)] or ["No misclassifications occurred in the evaluated rows."],
    }
    with class_index_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["index", "slug", "test_support"])
        writer.writeheader()
        counts = Counter(y_true)
        writer.writerows({"index": i, "slug": label, "test_support": counts[label]} for i, label in enumerate(labels))
    draw_confusion(matrix, labels, matrix_png)
    report_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    ev, lat = report["evaluation"], report["cpu_latency"]
    markdown = [
        "# FoodLence final model evaluation", "",
        f"- Model: `{report['model_version']}` ({report['model_artifact']})",
        f"- Approved classes: {len(approved)}; classes represented in test: {len(observed_labels)}",
        f"- Test rows: {len(rows)}; accuracy: {ev['accuracy']:.4f}; macro-F1: {ev['macro_f1_over_test_classes']:.4f}; weighted-F1: {ev['weighted_f1']:.4f}; micro-F1: {ev['micro_f1']:.4f}",
        f"- Macro precision: {ev['macro_precision']:.4f}; macro recall: {ev['macro_recall']:.4f}; allergen-class recall: {ev['allergen_class_recall']:.4f} ({ev['allergen_classes_evaluated']} classes)",
        f"- Misclassified rows: {ev['misclassified_rows']}",
        f"- CPU latency per phrase: median {lat['median_ms']:.3f} ms; p95 {lat['p95_ms']:.3f} ms; target <50 ms p95: {lat['target_under_50ms_p95_met']}",
        "", "## Confusion matrix", "",
        "See `confusion_matrix.png`. Axes use class indices; `confusion_matrix_class_index.csv` maps each index to its approved slug and test support.",
        "Metrics are from model-only argmax predictions. The backend confidence threshold and knowledge-base fallback are not included in these metrics.",
        "", "## Largest confusions", "",
    ]
    markdown.extend([f"- `{x['true']}` → `{x['predicted']}`: {x['count']}" for x in ev["top_confusion_pairs"]] or ["- None in this test run."])
    markdown += ["", "## Limitations", ""] + [f"- {x}" for x in report["test_set_caveats"]]
    report_md.write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(rows), "model_version": report["model_version"], "test_macro_f1": ev["macro_f1_over_test_classes"], "weighted_f1": ev["weighted_f1"], "allergen_recall": ev["allergen_class_recall"], "errors": ev["misclassified_rows"], "cpu_p95_ms": p95, "latency_target_met": p95 < 50, "report": str(report_md.relative_to(ROOT)), "confusion_matrix": str(matrix_png.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--output-dir", type=Path, default=REPORT_JSON.parent)
    args = parser.parse_args()
    main(args.model, args.output_dir)
