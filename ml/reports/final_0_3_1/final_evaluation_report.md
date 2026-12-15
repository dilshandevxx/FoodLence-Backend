# FoodLence final model evaluation

- Model: `0.3.1-taxonomy116-recall-calibrated-linearsvc` (ml\models\ingredient_classifier_116_recall_calibrated.joblib)
- Approved classes: 116; classes represented in test: 110
- Test rows: 482; accuracy: 0.7261; macro-F1: 0.2928; weighted-F1: 0.6227; micro-F1: 0.7261
- Macro precision: 0.2666; macro recall: 0.3364; allergen-class recall: 0.1569 (51 classes)
- Misclassified rows: 132
- CPU latency per phrase: median 3.978 ms; p95 5.980 ms; target <50 ms p95: True

## Confusion matrix

See `confusion_matrix.png`. Axes use class indices; `confusion_matrix_class_index.csv` maps each index to its approved slug and test support.
Metrics are from model-only argmax predictions. The backend confidence threshold and knowledge-base fallback are not included in these metrics.

## Largest confusions

- `soybean` → `e322_lecithin`: 5
- `e300_ascorbic_acid` → `e330_citric_acid`: 4
- `skim_milk_powder` → `cow_milk`: 4
- `e422_glycerol` → `e471_mono_and_diglycerides`: 3
- `cashew` → `e170_calcium_carbonate`: 3
- `e320_bha` → `e322_lecithin`: 3
- `cream` → `salt`: 3
- `e306_tocopherol_extract` → `cow_milk`: 3
- `cocoa_mass` → `glucose_syrup`: 3
- `baking_powder` → `e500_sodium_carbonates`: 3
- `wheat_grain` → `wheat_flour`: 3
- `e476_pgpr` → `e471_mono_and_diglycerides`: 3
- `soy_protein_isolate` → `vital_wheat_gluten`: 3
- `wheat_bran` → `wheat_flour`: 2
- `e250_sodium_nitrite` → `e500_sodium_carbonates`: 2
- `e420_sorbitol` → `e500_sodium_carbonates`: 2
- `e965_maltitol` → `maltodextrin`: 2
- `e955_sucralose` → `dextrose`: 2
- `e508_potassium_chloride` → `salt`: 2
- `e307_alpha_tocopherol` → `e101_riboflavin`: 2
- `barley` → `e500_sodium_carbonates`: 2
- `whole_egg` → `salt`: 2
- `e150a_plain_caramel` → `e170_calcium_carbonate`: 2
- `whey_protein_concentrate` → `vital_wheat_gluten`: 2
- `cheddar_cheese` → `salt`: 2
- `buttermilk` → `cow_milk`: 2
- `e407_carrageenan` → `e170_calcium_carbonate`: 1
- `e508_potassium_chloride` → `e500_sodium_carbonates`: 1
- `e551_silicon_dioxide` → `salt`: 1
- `e951_aspartame` → `e621_monosodium_glutamate`: 1

## Limitations

- The test split was evaluated in earlier project experiments and should not be treated as a pristine final benchmark.
- Normalized ingredient phrases can repeat across different source_id groups in the existing split, so results may overestimate performance on new products.
- This is an internal OCR holdout, not an independent external product-label evaluation.
