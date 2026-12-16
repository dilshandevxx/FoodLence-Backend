"""Isolated retraining checks. All scan and reviewer fields here are test fixtures."""
import json
import sys

import pytest

from ml import inference
from ml.training import retrain_from_inference_logs as retrain


@pytest.fixture
def log():
    return dict(scan_id="test-scan", scan_ingredient_id="test-mention",
                text="wheatt flour", is_precautionary="false",
                predicted_labels='[{"slug":"salt"}]', annotation_status="pending_review")


def test_pending_queue_cannot_train_or_be_overwritten(tmp_path, log):
    path = tmp_path / "queue.csv"
    retrain.write_queue([log], path)
    with pytest.raises(FileExistsError):
        retrain.write_queue([], path)
    with pytest.raises(ValueError, match="No human-reviewed"):
        retrain.validate_reviews(path, [log], {"salt"})


@pytest.mark.parametrize("change", [
    {"reviewer": ""}, {"approved_label": "unknown"}, {"text": "sugar"},
    {"scan_id": "wrong"}, {"scan_ingredient_id": "wrong"},
])
def test_invalid_review_rejected(tmp_path, log, change):
    row = dict(log, annotation_status="reviewed", reviewer="TEST_ONLY", approved_label="wheat_flour")
    path = tmp_path / "fixture.csv"
    retrain.write_queue([{**row, **change}], path)
    with pytest.raises(ValueError):
        retrain.validate_reviews(path, [log], {"wheat_flour"})


def test_candidate_round_trip(tmp_path, monkeypatch, log):
    if not all(p.exists() for p in (retrain.TRAIN, retrain.VAL, retrain.TEST)):
        pytest.skip("Local OCR splits required for candidate integration")
    path = tmp_path / "fixture.csv"
    out = tmp_path / "candidate"
    row = dict(log, annotation_status="reviewed", reviewer="TEST_ONLY", approved_label="wheat_flour")
    retrain.write_queue([row], path)
    monkeypatch.setattr(retrain, "fetch_logs", lambda: [log])
    monkeypatch.setattr(sys, "argv", ["retrain", "--reviews", str(path), "--output-dir", str(out)])
    retrain.main()
    report = json.loads(next(out.glob("*.json")).read_text())
    bundle = inference.load_model(next(out.glob("*.joblib")))
    assert next(out.glob("VERSION*")).read_text().strip() == report["version"]
    assert bundle["metadata"]["version"] == report["version"]
    assert bundle["metadata"]["candidate_only"]
    assert len(bundle["classes"]) == report["output_classes"] == 116
    assert report["reviewer_rows_included"] == 1
    assert report["merged_unique_training_rows"] == sum(
        report[k] for k in ("fit_rows", "calibration_rows", "excluded_calibration_rows")
    )
    monkeypatch.setattr(inference, "_BUNDLE", bundle)
    prediction = inference.predict_ingredients(log["text"])[0]
    assert prediction["predicted_entity"] == "wheat_flour"
    assert 0 <= prediction["confidence"] <= 1
