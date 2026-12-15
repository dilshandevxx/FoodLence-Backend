# Model 0.3.1 Per-Class Support and Error Analysis

- Artifact: `ml\models\ingredient_classifier_116_recall_calibrated.joblib` (0.3.1-taxonomy116-recall-calibrated-linearsvc)
- Reviewed train rows in approved taxonomy: 2153
- Reviewed test rows in approved taxonomy: 482 across 110 represented classes
- Approved classes: 116; classes in model output: 37
- Test rows whose true class is outside the model output set: 132
- Classes with no reviewed training rows: 0; classes with 1–4 reviewed training rows: 36

## Interpretation

This table evaluates model-only argmax predictions. Classes outside the model output set cannot be predicted by this artifact and therefore count as errors when present in test. KB matching and fallback are not included.
Support labels are triage markers only; they do not establish that more examples alone will fix a class. Keep products/source groups separated and add only reviewed labels to training data.

## Lowest-support and out-of-scope classes

- `all_purpose_flour`: train=1, test=1, model_output=false, errors=1
- `baking_powder`: train=15, test=3, model_output=false, errors=3
- `barley`: train=7, test=2, model_output=false, errors=2
- `butter_oil`: train=3, test=1, model_output=false, errors=1
- `buttermilk`: train=7, test=2, model_output=false, errors=2
- `cashew`: train=11, test=3, model_output=false, errors=3
- `cheddar_cheese`: train=12, test=2, model_output=false, errors=2
- `cheese`: train=5, test=1, model_output=false, errors=1
- `cocoa_mass`: train=15, test=4, model_output=false, errors=4
- `condensed_milk`: train=4, test=1, model_output=false, errors=1
- `cream`: train=14, test=3, model_output=false, errors=3
- `e110_sunset_yellow`: train=3, test=1, model_output=false, errors=1
- `e123_amaranth`: train=2, test=0, model_output=false, errors=0
- `e129_allura_red`: train=2, test=0, model_output=false, errors=0
- `e150a_plain_caramel`: train=14, test=3, model_output=false, errors=3
- `e150d_sulfite_ammonia_caramel`: train=8, test=1, model_output=false, errors=1
- `e160b_annatto`: train=6, test=1, model_output=false, errors=1
- `e171_titanium_dioxide`: train=4, test=1, model_output=false, errors=1
- `e202_potassium_sorbate`: train=9, test=2, model_output=false, errors=2
- `e222_sodium_hydrogen_sulfite`: train=3, test=1, model_output=false, errors=1
- `e250_sodium_nitrite`: train=6, test=2, model_output=false, errors=2
- `e251_sodium_nitrate`: train=1, test=1, model_output=false, errors=1
- `e260_acetic_acid`: train=12, test=3, model_output=false, errors=3
- `e300_ascorbic_acid`: train=22, test=5, model_output=false, errors=5
- `e306_tocopherol_extract`: train=9, test=3, model_output=false, errors=3
- `e307_alpha_tocopherol`: train=12, test=2, model_output=false, errors=2
- `e310_propyl_gallate`: train=2, test=1, model_output=false, errors=1
- `e319_tbhq`: train=2, test=0, model_output=false, errors=0
- `e320_bha`: train=15, test=4, model_output=false, errors=4
- `e321_bht`: train=7, test=2, model_output=false, errors=2
- `e407_carrageenan`: train=3, test=1, model_output=false, errors=1
- `e420_sorbitol`: train=8, test=2, model_output=false, errors=2
- `e422_glycerol`: train=14, test=4, model_output=false, errors=4
- `e440_pectin`: train=14, test=3, model_output=false, errors=3
- `e450_diphosphates`: train=9, test=2, model_output=false, errors=2
- `e472e_datem`: train=7, test=1, model_output=false, errors=1
- `e476_pgpr`: train=17, test=4, model_output=false, errors=4
- `e481_sodium_stearoyl_lactylate`: train=1, test=1, model_output=false, errors=1
- `e508_potassium_chloride`: train=11, test=3, model_output=false, errors=3
- `e551_silicon_dioxide`: train=7, test=1, model_output=false, errors=1
- `e627_disodium_guanylate`: train=9, test=1, model_output=false, errors=1
- `e631_disodium_inosinate`: train=13, test=2, model_output=false, errors=2
- `e951_aspartame`: train=5, test=1, model_output=false, errors=1
- `e955_sucralose`: train=6, test=2, model_output=false, errors=2
- `e965_maltitol`: train=8, test=2, model_output=false, errors=2
- `egg_powder`: train=2, test=1, model_output=false, errors=1
- `egg_yolk`: train=1, test=1, model_output=false, errors=1
- `ghee`: train=6, test=1, model_output=false, errors=1
- `hazelnut`: train=4, test=1, model_output=false, errors=1
- `lactose`: train=4, test=1, model_output=false, errors=1
- `malt`: train=1, test=1, model_output=false, errors=1
- `malt_extract`: train=5, test=1, model_output=false, errors=1
- `milk_powder`: train=2, test=1, model_output=false, errors=1
- `parmesan_cheese`: train=1, test=1, model_output=false, errors=1
- `peanut`: train=8, test=2, model_output=false, errors=2
- `peanut_butter`: train=2, test=0, model_output=false, errors=0
- `peanut_oil`: train=1, test=1, model_output=false, errors=1
- `rye`: train=1, test=1, model_output=false, errors=1
- `salmon`: train=2, test=1, model_output=false, errors=1
- `semolina`: train=2, test=1, model_output=false, errors=1
- `sesame_oil`: train=5, test=1, model_output=false, errors=1
- `shrimp`: train=1, test=1, model_output=false, errors=1
- `skim_milk_powder`: train=16, test=4, model_output=false, errors=4
- `sour_cream`: train=2, test=1, model_output=false, errors=1
- `soy_protein_concentrate`: train=2, test=1, model_output=false, errors=1
- `soy_protein_isolate`: train=14, test=3, model_output=false, errors=3
- `soy_sauce`: train=2, test=1, model_output=false, errors=1
- `soybean`: train=25, test=5, model_output=false, errors=5
- `squid`: train=2, test=0, model_output=false, errors=0
- `textured_vegetable_protein`: train=2, test=1, model_output=false, errors=1
- `walnut`: train=3, test=1, model_output=false, errors=1
- `wheat_bran`: train=11, test=2, model_output=false, errors=2
- `wheat_germ`: train=2, test=1, model_output=false, errors=1
- `wheat_grain`: train=11, test=3, model_output=false, errors=3
- `wheat_starch`: train=3, test=1, model_output=false, errors=1
- `whey_protein_concentrate`: train=8, test=2, model_output=false, errors=2
- `whey_protein_isolate`: train=1, test=1, model_output=false, errors=1
- `whole_egg`: train=11, test=2, model_output=false, errors=2
- `whole_milk_powder`: train=3, test=0, model_output=false, errors=0

Full per-class counts, recall, and common wrong predictions are in `per_class_support_error_analysis.csv`.
