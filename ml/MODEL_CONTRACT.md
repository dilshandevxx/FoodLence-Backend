# FoodLence Ingredient Model Contract (Contract C)

## Default model v0.4.0

The [evaluation report](reports/v0_4_0/comparison.md) covers the 116-class LinearSVC with global temperature scaling. Package the artifact with `ml/temperature.py` and scikit-learn 1.9.1. The version is stored in `ml/models/v0_4_0/VERSION` and the bundle metadata.

Run from the repository root with fresh output directories. The first command requires the approved taxonomy records, earlier model artifacts and existing splits. The second runs in the local backend container with its seeded database.

```powershell
python -m ml.training.train_temperature_model --output ml/models/v0_4_0_repeat
docker compose exec -T backend python -m ml.evaluation.evaluate_hybrid_pipeline --output-dir ml/reports/v0_4_0_repeat
```

The Docker command evaluates the configured backend model. The backend uses `ML_MODEL_PATH`. Standalone `ml.inference.load_model()` reads `FOODLENCE_MODEL_PATH` when no explicit path is supplied.

## Label contract

- Model labels are stable `kb.ingredients.slug` values.
- Human-readable names and allergen/additive facts come from the backend knowledge base, not the classifier.
- The classifier can predict all 116 approved slugs.

## Runtime artifact

- Artifact: `ml/models/v0_4_0/ingredient_classifier.joblib`
- Version: `0.4.0-taxonomy116-temperature-linearsvc`
- Bundle keys: `pipeline`, `classes`, `metadata`.
- The scikit-learn pipeline exposes `predict()` and calibrated `predict_proba()`.
- `metadata.confidence_is_calibrated` must be true and the label contract must equal `kb.ingredients.slug`; the loader rejects incompatible bundles.
- Model loading is lazy and cached. Set `ML_MODEL_PATH` to override the artifact path.

## Prediction behavior

`ml.inference.predict_ingredients(ocr_text, threshold=0.90)` returns one record per segmented phrase with:

| Field | Meaning |
|---|---|
| `raw_segment` | Phrase extracted from OCR text |
| `predicted_entity` | Candidate database slug |
| `confidence` | Calibrated top-class probability, rounded to four decimals |
| `is_low_confidence` | True when confidence is below the configured threshold |
| `is_precautionary` | Whether the phrase contains a recognized precautionary marker |
| `model_version` | Version recorded in the artifact metadata |

In backend analysis, deterministic exact/alias KB results take precedence. The model candidate is accepted only at or above `CONFIDENCE_THRESHOLD` and if its slug resolves in the database. Low-confidence, unsupported, or unresolved cases use the deterministic KB matcher. If ML is disabled or unavailable, the existing KB-only analyzer remains active.

## Threshold evidence and limits

Version 0.4.0 retains the previous **0.90** threshold. On internal validation data, 453 of 485 approved-class rows cleared it and 452 were correct. Eight of 62 validation rows outside the taxonomy also cleared it. These figures describe the classifier before KB precedence.

The calibration subset covered 63 classes. Confidence for the other 53 relies on the shared temperature. A high score alone cannot establish whether an ingredient belongs to this taxonomy.

## Configuration

```dotenv
ML_ENABLED=True
ML_MODEL_PATH=ml/models/v0_4_0/ingredient_classifier.joblib
CONFIDENCE_THRESHOLD=0.90
```

For rollback, set `ML_MODEL_PATH=ml/models/legacy/ingredient_classifier_116_recall_calibrated.joblib` in the backend environment and restart the process. The standalone image includes only v0.4.0. Mount the approved rollback file read-only at the configured path before starting that image. Development Compose already mounts the host ML directory. Recreate the backend container to apply environment overrides. Set `ML_ENABLED=False` for KB-only mode.
