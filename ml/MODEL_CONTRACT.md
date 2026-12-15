# FoodLence Ingredient Model Contract (Contract C)

## Label contract

- Model labels are stable `kb.ingredients.slug` values.
- Human-readable names and allergen/additive facts come from the backend knowledge base, not the classifier.
- The approved taxonomy contains 116 slugs. The calibrated model currently covers 37 of them; the other 79 require knowledge-base matching/fallback.

## Runtime artifact

- Artifact: `ml/models/ingredient_classifier_116_recall_calibrated.joblib`
- Version: `0.3.1-taxonomy116-recall-calibrated-linearsvc`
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

The current threshold is **0.90**, selected on the validation split from a sweep of 0.50–0.95. At 0.90, 274 of 485 approved-class validation rows were accepted (56.5% coverage); 268 were correct (97.8% selective accuracy). Six accepted rows had a true class outside the calibrated model's 37-class scope. Exact/alias KB matching is therefore checked first. This threshold is a validation-tuned operating point, not a medical safety guarantee.

The calibrated artifact is trained only for 37 classes. The remaining 79 approved slugs must not be assigned a model probability; they are handled through KB matching/fallback. A high score does not reliably detect arbitrary unknown ingredients, so this artifact is not a standalone open-set recognizer. Do not enable ML in production without validating the database seed, deployment path, and end-to-end behavior.

## Configuration

```dotenv
ML_ENABLED=False
ML_MODEL_PATH=ml/models/ingredient_classifier_116_recall_calibrated.joblib
CONFIDENCE_THRESHOLD=0.90
```

Keep `ML_ENABLED=False` until deployment and API integration have been verified. ML remains opt-in; the model artifact does not silently replace the KB-only default.
