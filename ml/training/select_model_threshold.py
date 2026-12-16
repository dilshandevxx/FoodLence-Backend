"""Select a conservative confidence cutoff using validation data only."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "ml" / "models" / "legacy" / "ingredient_classifier_116_recall_calibrated.joblib"
APPROVAL = ROOT / "review" / "taxonomy_freeze_approval.json"
VALIDATION = ROOT / "ml" / "data" / "splits" / "val.csv"
OUT = ROOT / "ml" / "reports" / "taxonomy_116_recall_threshold_sweep.json"


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    bundle = joblib.load(MODEL)
    model = bundle["pipeline"]
    model_classes = list(bundle["classes"])
    supported = set(model_classes)
    approved = set(json.loads(APPROVAL.read_text(encoding="utf-8"))["approved_slugs"])
    with VALIDATION.open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("annotation_status", "").casefold() == "reviewed" and r.get("label") in approved and r.get("text", "").strip()]
    probs = model.predict_proba([r["text"] for r in rows])
    classes = list(model.classes_)
    records = []
    for row, values in zip(rows, probs):
        index = int(values.argmax())
        records.append((row["label"], classes[index], float(values[index]), row["label"] in supported))
    sweep = []
    for step in range(50, 100, 5):
        threshold = step / 100
        accepted = [r for r in records if r[2] >= threshold]
        correct = sum(expected == predicted for expected, predicted, _, _ in accepted)
        known_accept = sum(is_supported for _, _, _, is_supported in accepted)
        sweep.append({"threshold": threshold, "accepted": len(accepted), "coverage": len(accepted) / len(records) if records else 0.0, "correct": correct, "selective_accuracy": correct / len(accepted) if accepted else None, "accepted_supported_class_rows": known_accept, "accepted_out_of_model_scope_rows": len(accepted) - known_accept})
    eligible = [r for r in sweep if r["selective_accuracy"] is not None and r["selective_accuracy"] >= 0.975]
    selected = max(eligible, key=lambda r: r["coverage"]) if eligible else None
    result = {
        "model_version": bundle["metadata"]["version"], "validation_rows": len(records), "approved_classes": len(approved), "model_supported_classes": len(supported), "knowledge_base_fallback_classes": sorted(approved - supported),
        "selection_rule": "maximum coverage among tested thresholds with >=97.5% selective accuracy; a deterministic exact/alias database match takes precedence at inference",
        "selected_threshold": selected["threshold"] if selected else None,
        "selected_metrics": selected,
        "sweep": sweep,
        "limits": ["Threshold was selected on validation data; report these validation figures as tuning estimates.", "The selected cutoff may still accept some known classes outside the model scope; exact/alias KB matches therefore take precedence, and lower-confidence or unresolved predictions fall back to KB.", "Arbitrary unseen ingredients can still receive high model scores; this is not a substitute for a dedicated OOD detector."]
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"selected_threshold": result["selected_threshold"], "selected_metrics": selected, "sweep": sweep, "report": str(OUT.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    main()
