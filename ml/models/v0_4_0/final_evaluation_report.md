# FoodLence final model evaluation

- Model: `0.4.0-taxonomy116-temperature-linearsvc` (ml\models\v0_4_0\ingredient_classifier.joblib)
- Approved classes: 116; classes represented in test: 110
- Test rows: 482; accuracy: 0.9917; macro-F1: 0.9801; weighted-F1: 0.9909; micro-F1: 0.9917
- Macro precision: 0.9780; macro recall: 0.9877; allergen-class recall: 0.9799 (51 classes)
- Misclassified rows: 4
- CPU latency per phrase: median 1.012 ms; p95 2.424 ms; target <50 ms p95: True

## Confusion matrix

See `confusion_matrix.png`. Axes use class indices; `confusion_matrix_class_index.csv` maps each index to its approved slug and test support.
Metrics are from model-only argmax predictions. The backend confidence threshold and knowledge-base fallback are not included in these metrics.

## Largest confusions

- `buttermilk` → `textured_vegetable_protein`: 2
- `e331_sodium_citrate` → `e251_sodium_nitrate`: 1
- `wheat_flour` → `wheat_grain`: 1

## Limitations

- The test split was evaluated in earlier project experiments and should not be treated as a pristine final benchmark.
- Normalized ingredient phrases can repeat across different source_id groups in the existing split, so results may overestimate performance on new products.
- This is an internal OCR holdout, not an independent external product-label evaluation.
