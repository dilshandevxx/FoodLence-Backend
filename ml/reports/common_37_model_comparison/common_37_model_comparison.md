# Shared-class model comparison

- Test rows: 350
- Shared classes: 37

| Model | Accuracy | Macro-F1 | Weighted-F1 | Macro precision | Macro recall | Allergen recall | Errors | Approx. ms/phrase |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.2.1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0.0230 |
| 0.3.1 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0.0313 |

## Scope notes

- Only test rows whose true labels are in both artifacts' shared class set are included.
- Both models are restricted to selecting one of the shared classes; this is a closed-set comparison and does not measure unknown-class rejection.
- The 0.2.1 LinearSVC uses decision_function scores, not calibrated probabilities; confidence and threshold behavior are not compared.
- This is model-only and does not include deterministic database matches, KB fallback, or allergen resolution.
- The existing internal test split has been repeatedly evaluated and contains normalized phrase overlap across source groups; it is not a pristine independent benchmark.

Per-class results are in `common_37_per_class_metrics.csv`.
