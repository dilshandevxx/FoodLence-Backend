# Hybrid ML + knowledge-base evaluation

- Rows evaluated: 532 / 546 reviewed rows
- Classes: 156
- Engine modes: `{"ml_hybrid": 546}`
- Match methods: `{"alias": 31, "exact": 249, "fuzzy": 57, "model": 119, "unmatched": 76}`
- Accuracy: 0.8421
- Macro-F1: 0.7583; weighted-F1: 0.8621; allergen-class recall: 0.8762
- Low-confidence rows: 147; multi-segment rows excluded: 14

## Limitations

- The test split has been reused for model development and is not an independent final benchmark.
- Normalized ingredient phrases overlap between source groups and can inflate performance on unseen products.
- Only one-segment rows can be compared unambiguously to the row-level gold label; multi-segment rows are excluded and counted.
- The database snapshot is the local seed state; results depend on its contents.
- This is a text-only hybrid analyzer evaluation; OCR image recognition quality is not measured.

Per-class results are in `hybrid_per_class_metrics.csv`.
