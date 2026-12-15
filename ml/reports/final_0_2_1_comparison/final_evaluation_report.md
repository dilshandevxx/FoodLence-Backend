# FoodLence final model evaluation

- Model: `0.2.1-taxonomy116-recall-tuned-linearsvc` (ml\models\ingredient_classifier_116_recall_tuned.joblib)
- Approved classes: 116; classes represented in test: 110
- Test rows: 482; accuracy: 0.9959; macro-F1: 0.9882; weighted-F1: 0.9951; micro-F1: 0.9959
- Macro precision: 0.9864; macro recall: 0.9907; allergen-class recall: 0.9799 (51 classes)
- Misclassified rows: 2
- CPU latency per phrase: median 0.719 ms; p95 0.937 ms; target <50 ms p95: True

## Confusion matrix

See `confusion_matrix.png`. Axes use class indices; `confusion_matrix_class_index.csv` maps each index to its approved slug and test support.
Metrics are from model-only argmax predictions. The backend confidence threshold and knowledge-base fallback are not included in these metrics.

## Largest confusions

- `wheat_flour` → `wheat_grain`: 1
- `whey_protein_isolate` → `soy_protein_isolate`: 1

## Limitations

- The test split was evaluated in earlier project experiments and should not be treated as a pristine final benchmark.
- Normalized ingredient phrases can repeat across different source_id groups in the existing split, so results may overestimate performance on new products.
- This is an internal OCR holdout, not an independent external product-label evaluation.
