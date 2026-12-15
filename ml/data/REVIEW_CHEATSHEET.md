# FoodLence OCR Phrase Review Cheatsheet

Generated from [ocr_phrase_review_queue.csv](file:///e:/Foodlence/FoodLence-Backend/ml/data/annotated/ocr_phrase_review_queue.csv) and verified against the **323** seeded `in_db_seed=true` slugs in [entities.csv](file:///e:/Foodlence/FoodLence-Backend/ml/data/entities.csv).

## 1. Fast Batch Order in `review_ui.html` (`http://localhost:8080/review_ui.html`)

| Step | Filter `Tier` | Phrases | Mentions | Action in UI |
| :--- | :--- | ---: | ---: | :--- |
| 1 | `exact_db` | 145 | 1,725 | Skim page (`200/page`) → **Approve All Suggested on Page** |
| 2 | `e_ins_code` | 110 | 491 | Skim page → **Approve All Suggested on Page** *(double-check bare codes like `322`, `500`)* |
| 3 | `functional_header` | 41 | 516 | Skim page → **Reject All on Page** |
| 4 | `rejected_noise` | 228 | 526 | Skim page → **Reject All on Page** *(check none are valid codes)* |
| 5 | `fuzzy_suggestion` | 206 | 517 | Review individually using Section 2 below (`✓` vs `✕` / edit) |
| 6 | `proposed_only` | 54 | 785 | Mark **`?`** (Ambiguous) unless mapped in Section 3 below |
| 7 | `unmatched` (`count >= 5`) | 198 | 2,042 | Use Section 4 table below (covers **2,042** of `6,768` unmatched mentions) |

---

## 2. All `fuzzy_suggestion` Rows (206 Phrases → 517 Mentions)

Review carefully—most are plurals/OCR typos, **but false matches (like `Lactase → lactose`) must be rejected or changed to `?`!**

| Count | OCR Phrase | Suggested Slug | Score | Action | Notes |
| ---: | :--- | :--- | ---: | :--- | :--- |
| 29 | `Almonds` | `almond` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'almond'; verify before approval |
| 20 | `PALMOLEIN` | `palm_olein` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 11 | `REFINED PALM OIL` | `palm_olein` | 0.882 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 9 | `peanuts` | `peanut` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'peanut'; verify before approval |
| 6 | `Lactase` | `lactose` | 0.857 | **?** (Not `lactose`!) | Lactase is an enzyme, NOT milk sugar `lactose`. |
| 6 | `REFINED PALMOLEIN` | `palm_olein` | 0.971 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 6 | `SOYA. PROTEIN ISOLATE` | `soy_protein_isolate` | 0.974 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 5 | `Cashewnuts (13%*)` | `cashew` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 5 | `MONO- AND DI-GLYCERIDES OF FATTY ACIDS` | `e471_mono_and_diglycerides` | 0.986 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 5 | `Onions` | `onion` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'onion'; verify before approval. |
| 5 | `PASTEURIZED MILK` | `cow_milk` | 0.938 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 5 | `Refined Palmolein Oil` | `palm_olein` | 0.872 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 5 | `Walnuts` | `walnut` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'walnut'; verify before approval |
| 4 | `222` | `e222_sodium_hydrogen_sulfite` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 4 | `452` | `e452_polyphosphates` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 4 | `508` | `e508_potassium_chloride` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 4 | `Cornstarch` | `corn_starch` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 4 | `HAZELNUTS (10.9%)` | `hazelnut` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'hazelnut'; verify before approv |
| 4 | `Methylcellulose` | `e461_methyl_cellulose` | 0.968 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `491` | `e491_sorbitan_monostearate` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 3 | `Calciurn Carbonate` | `e170_calcium_carbonate` | 0.914 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `coconut powder (10%)` | `cocoa_powder` | 0.846 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Com Starch` | `corn_starch` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Cow's Milk` | `cow_milk` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `INS 503ii` | `e503_ammonium_carbonates` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `MALTO DEXTRIN` | `maltodextrin` | 0.960 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Potassium Bicarbonate` | `e501_potassium_carbonates` | 0.927 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `SALMON MEAL` | `almond_flour` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Sodium Chioride` | `salt` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `sodium metabisulphite` | `e223_sodium_metabisulfite` | 0.927 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Soya Sauce` | `soy_sauce` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Soybeans ‘` | `soybean` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'soybean'; verify before approva |
| 3 | `Sucrose` | `e955_sucralose` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Tumeric` | `turmeric` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `WHEAT Fiour` | `wheat_flour` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Wheat Four` | `wheat_flour` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `Wheat Solids (54.2%)` | `whey` | 0.870 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 3 | `WHOLE EGGS` | `whole_egg` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'whole egg'; verify before appro |
| 2 | `440` | `e440_pectin` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 2 | `ascorbic ack` | `e300_ascorbic_acid` | 0.880 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Bakin Powder` | `baking_powder` | 0.960 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Caloum Carbonate` | `e170_calcium_carbonate` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `CASHEW NUTS` | `cashew` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'cashew nut'; verify before appr |
| 2 | `DISODUM INOSINATE` | `e631_disodium_inosinate` | 0.971 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `INS 500i` | `e500_sodium_carbonates` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Maize Storch` | `corn_starch` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Maltito!` | `e965_maltitol` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `MMAIDA` | `wheat_flour` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Palm Oi` | `palm_oil` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Palmotein` | `palm_olein` | 0.842 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `REFINED WHEAT ELOUR` | `wheat_flour` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Refined Wheot Flour (43.80%)` | `wheat_flour` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Sodium Henzoate` | `e211_sodium_benzoate` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Sodium Stearoyl-2-Lactylate` | `e481_sodium_stearoyl_lactylate` | 0.962 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `Steviol glycoside` | `e960_steviol_glycosides` | 0.971 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `SUNFLOWER OM` | `sunflower_oil` | 0.880 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 2 | `TAMARIND"` | `tamari` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `& 110` | `e110_sunset_yellow` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `& 124` | `e124_ponceau_4r` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `£133` | `e133_brilliant_blue` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `151` | `e151_brilliant_black` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `160a` | `e160a_beta_carotene` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `319` | `e319_tbhq` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `412` | `e412_guar_gum` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `501` | `e501_potassium_carbonates` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `504` | `e504_magnesium_carbonates` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `509` | `e509_calcium_chloride` | 0.950 | Verify → **✓** or edit | Standalone 3-4 digit number matches seed E-number; verify additive con |
| 1 | `ASCORBIC ACIO` | `e300_ascorbic_acid` | 0.923 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Ascorbk Acid` | `e300_ascorbic_acid` | 0.880 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Black Papper` | `black_pepper` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Black Pepner` | `black_pepper` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Black Popper` | `black_pepper` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `BRILLIANT BLUE SCH` | `e133_brilliant_blue` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Brown Sagar` | `brown_sugar` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Caicium Carbonate` | `e170_calcium_carbonate` | 0.941 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Calcaim Carbonate` | `e170_calcium_carbonate` | 0.941 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Calciuin Carbonate` | `e170_calcium_carbonate` | 0.914 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `CALCIUM SODATE` | `e203_calcium_sorbate` | 0.897 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Calehum Carbonate` | `e170_calcium_carbonate` | 0.882 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Cane Suger` | `cane_sugar` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `CANOLA OL` | `canola_oil` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Cashews` | `cashew` | 0.950 | Verify → **✓** or edit | Plural/inflected match to seeded term 'cashew'; verify before approval |
| 1 | `Cheddar cheast > (50%)` | `cheddar_cheese` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Cheddar Chosse` | `cheddar_cheese` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Cheese 3` | `cheese` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Citic Acid` | `e330_citric_acid` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Citric Aci` | `e330_citric_acid` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Citric Acidl` | `e330_citric_acid` | 0.957 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `citric ack` | `e330_citric_acid` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Citrig Acid` | `e330_citric_acid` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Cocca Powder` | `cocoa_powder` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Cocoa sds` | `cocoa_mass` | 0.842 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Coconut of` | `coconut_oil` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Coconut Oi` | `coconut_oil` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `coconut ol` | `coconut_oil` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Coiciuim Carbonate` | `e170_calcium_carbonate` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Cokium Carbonate` | `e170_calcium_carbonate` | 0.848 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Comnflour` | `corn_starch` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `CTRIC ACID` | `e330_citric_acid` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Date` | `e472e_datem` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `DATE M` | `e472e_datem` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Detrose` | `dextrose` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Dettrose` | `dextrose` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `DISODIUM 5°RBONUCLETTDES` | `e635_disodium_5_ribonucleotides` | 0.920 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `DISODIUM INOSIVATE` | `e631_disodium_inosinate` | 0.944 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Disodium s'-ribonucleotides` | `e635_disodium_5_ribonucleotides` | 0.962 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `DISODIUM SUANTLATE` | `e627_disodium_guanylate` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `DISUDUM INOSINATE` | `e631_disodium_inosinate` | 0.914 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `E 160c` | `e160c_paprika_extract` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Ginge` | `ginger` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `_Gingelly Oib` | `sesame_oil` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `guar gumi` | `e412_guar_gum` | 0.941 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `INS 15O0C` | `e150c_ammonia_caramel` | 0.941 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `INS 41 5` | `e415_xanthan_gum` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `INS 4722` | `e422_glycerol` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `INS 500ii` | `e500_sodium_carbonates` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `INS 503i` | `e503_ammonium_carbonates` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `LACTIC AI` | `e270_lactic_acid` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Locust Bean Gam` | `e410_locust_bean_gum` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MADA` | `wheat_flour` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Maia` | `wheat_flour` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MALTODEXTAN` | `maltodextrin` | 0.870 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Maltodextriri` | `maltodextrin` | 0.880 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MALTOOEXTRIN` | `maltodextrin` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MALTOPEXTRIN` | `maltodextrin` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Manosodium Glutamate` | `e621_monosodium_glutamate` | 0.950 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Matic Acid` | `e260_acetic_acid` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Mattodextrin` | `maltodextrin` | 0.917 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Mazzarelia Cheese` | `mozzarella_cheese` | 0.882 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Methylceltulose` | `e461_methyl_cellulose` | 0.903 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MO: OSODIUM GLUTAMATE` | `e621_monosodium_glutamate` | 0.950 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MONcsODIUM GLUTAMATE` | `e621_monosodium_glutamate` | 0.950 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MoncsoniUM. GLUTAMATE` | `e621_monosodium_glutamate` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `MONCSQDILM GLUTAMATE` | `e621_monosodium_glutamate` | 0.850 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Mondsodium Glutamate` | `e621_monosodium_glutamate` | 0.950 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Mono- and Di-Glycerides of Fatty Adds` | `e471_mono_and_diglycerides` | 0.944 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `mono. and dighycerides of fatty acids` | `e471_mono_and_diglycerides` | 0.972 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Monosadium Glutamata` | `e621_monosodium_glutamate` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `monosodium ghitamate` | `e621_monosodium_glutamate` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `monosodium ghitamats` | `e621_monosodium_glutamate` | 0.850 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Monosodium Giutamate` | `e621_monosodium_glutamate` | 0.950 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `ocoa Butter` | `cocoa_butter` | 0.957 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `@ocoa Mass` | `cocoa_mass` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Paim Oil` | `palm_oil` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Palm Gil` | `palm_oil` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Palm Ol` | `palm_oil` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Palmoiein` | `palm_olein` | 0.842 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Paprika Eetrect` | `e160c_paprika_extract` | 0.867 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `parmesan chéese` | `parmesan_cheese` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Peanu': / 3%` | `peanut` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Pecin` | `e440_pectin` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Polm Oil’` | `palm_oil` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Potassium ‘Bhloride` | `e508_potassium_chloride` | 0.944 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Potassium Phloride` | `e508_potassium_chloride` | 0.944 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Potato Starcly` | `potato_starch` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Propylene olycl` | `e1520_propylene_glycol` | 0.903 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `REFINED PALM OLE OIL` | `palm_olein` | 0.895 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `REFINED PALM OLEIN OIL` | `palm_olein` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `REFINED PALM OLEIN OX` | `palm_olein` | 0.923 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `REFINED WHEAT E.OUR` | `wheat_flour` | 0.895 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Refined Wheat four` | `wheat_flour` | 0.973 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Refined wheat fur` | `wheat_flour` | 0.944 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Refined Wheat liour` | `wheat_flour` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `REFINED WHEST FLOUR` | `wheat_flour` | 0.947 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Retined Sugar` | `cane_sugar` | 0.923 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `ribofiavin` | `e101_riboflavin` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Say Protein Concentrate` | `soy_protein_concentrate` | 0.957 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Semoline` | `semolina` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Sesame di` | `sesame_oil` | 0.842 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `SESAME OQ"` | `sesame_oil` | 0.842 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Sesame ti` | `sesame_oil` | 0.842 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Siicon. Dioxide` | `e551_silicon_dioxide` | 0.966 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Skiei-Milk Powder (8.5%)` | `skim_milk_powder` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Skimmed Milk Pawder` | `skim_milk_powder` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Skimmeg milk owder` | `skim_milk_powder` | 0.882 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Skinimed Milk Powder` | `skim_milk_powder` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Sodium Crate` | `e331_sodium_citrate` | 0.923 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `SODIUM SULFATE` | `e221_sodium_sulfite` | 0.929 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Sodiurn Stearoyl-2-Loctylate` | `e481_sodium_stearoyl_lactylate` | 0.868 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `SOOKIM CARBONATE` | `e500_sodium_carbonates` | 0.848 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `SOORIM CARBONATE` | `e500_sodium_carbonates` | 0.848 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `SOOWUM CARBONATE` | `e500_sodium_carbonates` | 0.848 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Soya Bean 0` | `soybean` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Soya Sauice` | `soy_sauce` | 0.900 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Stevio! glycoside` | `e960_steviol_glycosides` | 0.941 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `sulphite ammonia caramet` | `e150d_sulfite_ammonia_caramel` | 0.894 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Sunflower Gil` | `sunflower_oil` | 0.923 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `SUNFLOWER Of` | `sunflower_oil` | 0.880 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Tapioca Storch` | `tapioca_starch` | 0.929 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Tomato Paste \| /‘/9` | `tomato_paste` | 0.923 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `trot (1.5%)` | `trout` | 0.889 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `téxtured vegetable proten` | `textured_vegetable_protein` | 0.941 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Vanilia extract` | `vanilla_extract` | 0.933 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `VANILLAI` | `vanillin` | 0.875 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Wh Wheat Flour (29.6%)` | `wheat_flour` | 0.880 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `WHEAT FLGUR` | `wheat_flour` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `wheat flout` | `wheat_flour` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Wheat Hour` | `wheat_flour` | 0.857 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Wheat =lour` | `wheat_flour` | 0.952 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `wheat yan` | `wheat_bran` | 0.842 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `WHEY PROTEIN.ISQLATE` | `whey_protein_isolate` | 0.950 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Xanthan Guin` | `e415_xanthan_gum` | 0.870 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `XANTHAN GUM iN` | `e415_xanthan_gum` | 0.880 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Xanthan Gur` | `e415_xanthan_gum` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `Xanthan Gut` | `e415_xanthan_gum` | 0.909 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |
| 1 | `XYLTOL (5%)` | `e967_xylitol` | 0.923 | Verify → **✓** or edit | Fuzzy OCR suggestion only; verify against image before approval. |

---

## 3. All `proposed_only` Rows (54 Phrases → 785 Mentions)

These matched `PROPOSED::` classes in `entities.csv` (not yet in Deemantha's SQL seed). Per `ANNOTATION_GUIDELINES.md`, **never use `PROPOSED::` as a label**—mark **`?`** unless there is an exact approved seed equivalent.

| Count | OCR Phrase | Proposed Gap | What to do | Why |
| ---: | :--- | :--- | :--- | :--- |
| 344 | `Sugar` | `sugar` | **?** (Ambiguous) | `sugar` not in DB seed yet—ask Deemantha to add. |
| 85 | `Milk Solids` | `milk_solids` | **?** (Ambiguous) | `milk_solids` not in DB seed yet—ask Deemantha to add. |
| 35 | `Onion Powder` | `onion_powder` | Type `onion` → **✓** *(or **`?`**)* | Seed only has `onion` (not separate `onion_powder`). |
| 24 | `GARLIC POWDER` | `garlic_powder` | Type `garlic` → **✓** *(or **`?`**)* | Seed only has `garlic` (not separate `garlic_powder`). |
| 19 | `HONEY` | `honey` | **?** (Ambiguous) | `honey` not in DB seed yet—ask Deemantha to add. |
| 18 | `Skimmed Milk Powder` | `skimmed_milk_powder` | Type `skim_milk_powder` → **✓** | Seed uses `skim_milk_powder` (exact match). |
| 17 | `whey powder` | `whey_powder` | Type `whey` → **✓** | `seed_ingredients.sql` alias `'whey powder'` → `whey`. |
| 15 | `Sea Salt` | `sea_salt` | **?** (Ambiguous) | `sea_salt` not in DB seed yet—ask Deemantha to add. |
| 14 | `Whole Wheat flour` | `whole_wheat_flour` | **?** (Ambiguous) | `whole_wheat_flour` not in DB seed yet—ask Deemantha to add. |
| 13 | `Corn flour` | `corn_flour` | **?** (Ambiguous) | `corn_flour` not in DB seed yet—ask Deemantha to add. |
| 12 | `Paprika` | `paprika` | **?** (or `e160c_paprika_extract` if extract) | Whole spice `paprika` is not in seed; only `e160c_paprika_extract` exists. |
| 10 | `Molasses` | `molasses` | **?** (Ambiguous) | `molasses` not in DB seed yet—ask Deemantha to add. |
| 10 | `TOMATO POWDER` | `tomato_powder` | **?** (Ambiguous) | `tomato_powder` not in DB seed yet—ask Deemantha to add. |
| 9 | `Clove` | `clove` | **?** (Ambiguous) | `clove` not in DB seed yet—ask Deemantha to add. |
| 9 | `Nutmeg` | `nutmeg` | **?** (Ambiguous) | `nutmeg` not in DB seed yet—ask Deemantha to add. |
| 8 | `CHICKPEA FLOUR` | `chickpea_flour` | **?** (Ambiguous) | `chickpea_flour` not in DB seed yet—ask Deemantha to add. |
| 8 | `rice bran oil (5%)` | `rice_bran_oil` | **?** (Ambiguous) | `rice_bran_oil` not in DB seed yet—ask Deemantha to add. |
| 8 | `Rolled Oats` | `rolled_oats` | **?** (Ambiguous) | `rolled_oats` not in DB seed yet—ask Deemantha to add. |
| 7 | `Corn Syrup` | `corn_syrup` | **?** (Ambiguous) | `corn_syrup` not in DB seed yet—ask Deemantha to add. |
| 7 | `oat flour` | `oat_flour` | **?** (Ambiguous) | `oat_flour` not in DB seed yet—ask Deemantha to add. |
| 7 | `Rapeseed Oil` | `rapeseed_oil` | Type `canola_oil` → **✓** | Check Sample OCR; low-erucic rapeseed = `canola_oil`. |
| 7 | `SODIUM BICARBONATE` | `sodium_bicarbonate` | Type `e500_sodium_carbonates` → **✓** | Sodium bicarbonate is E500 (`e500_sodium_carbonates`). |
| 7 | `\| vegetable fat` | `vegetable_fat` | **?** (Ambiguous) | `vegetable_fat` not in DB seed yet—ask Deemantha to add. |
| 6 | `Coriander` | `coriander` | **?** (Ambiguous) | `coriander` not in DB seed yet—ask Deemantha to add. |
| 5 | `Banana Puree` | `banana_puree` | **?** (Ambiguous) | `banana_puree` not in DB seed yet—ask Deemantha to add. |
| 5 | `invert Sugar Syrup` | `invert_sugar_syrup` | **?** (Ambiguous) | `invert_sugar_syrup` not in DB seed yet—ask Deemantha to add. |
| 5 | `Malic Acid` | `malic_acid` | **?** (Ambiguous) | `malic_acid` not in DB seed yet—ask Deemantha to add. |
| 5 | `Olive Oil` | `olive_oil` | **?** (Ambiguous) | `olive_oil` not in DB seed yet—ask Deemantha to add. |
| 4 | `Milk Protein Concentrate` | `milk_protein_concentrate` | **?** (Ambiguous) | `milk_protein_concentrate` not in DB seed yet—ask Deemantha to add. |
| 4 | `strawberry puree` | `strawberry_puree` | **?** (Ambiguous) | `strawberry_puree` not in DB seed yet—ask Deemantha to add. |
| 4 | `Wheat Gluten` | `wheat_gluten` | **?** (Ambiguous) | `wheat_gluten` not in DB seed yet—ask Deemantha to add. |
| 3 | `Basil` | `basil` | **?** (Ambiguous) | `basil` not in DB seed yet—ask Deemantha to add. |
| 3 | `CALCIUM LACTATE` | `calcium_lactate` | **?** (Ambiguous) | `calcium_lactate` not in DB seed yet—ask Deemantha to add. |
| 3 | `Onion Flakes (1.15%)` | `onion_flakes` | **?** (Ambiguous) | `onion_flakes` not in DB seed yet—ask Deemantha to add. |
| 3 | `PEA PROTEIN` | `pea_protein` | **?** (Ambiguous) | `pea_protein` not in DB seed yet—ask Deemantha to add. |
| 3 | `POTASSIUM CARBONATE` | `potassium_carbonate` | **?** (Ambiguous) | `potassium_carbonate` not in DB seed yet—ask Deemantha to add. |
| 3 | `Potato Flakes` | `potato_flakes` | **?** (Ambiguous) | `potato_flakes` not in DB seed yet—ask Deemantha to add. |
| 3 | `raspberry-puree` | `raspberry_puree` | **?** (Ambiguous) | `raspberry_puree` not in DB seed yet—ask Deemantha to add. |
| 3 | `Rice Protein` | `rice_protein` | **?** (Ambiguous) | `rice_protein` not in DB seed yet—ask Deemantha to add. |
| 3 | `SODIUM CARBONATE` | `sodium_carbonate` | **?** (Ambiguous) | `sodium_carbonate` not in DB seed yet—ask Deemantha to add. |
| 3 | `Soybean Oil` | `soybean_oil` | **?** (Ambiguous) | `soybean_oil` not in DB seed yet—ask Deemantha to add. |
| 3 | `Thyme` | `thyme` | **?** (Ambiguous) | `thyme` not in DB seed yet—ask Deemantha to add. |
| 3 | `White Pepper` | `white_pepper` | **?** (Ambiguous) | `white_pepper` not in DB seed yet—ask Deemantha to add. |
| 2 | `Chili Powder` | `chili_powder` | **?** (Ambiguous) | `chili_powder` not in DB seed yet—ask Deemantha to add. |
| 2 | `Cumin (1.1%)` | `cumin` | **?** (Ambiguous) | `cumin` not in DB seed yet—ask Deemantha to add. |
| 2 | `DESICCATED COCONUT 23.5%` | `desiccated_coconut` | **?** (Ambiguous) | `desiccated_coconut` not in DB seed yet—ask Deemantha to add. |
| 2 | `EGG YOLK POWDER` | `egg_yolk_powder` | **?** (Ambiguous) | `egg_yolk_powder` not in DB seed yet—ask Deemantha to add. |
| 2 | `lemon juice concentrate` | `lemon_juice_concentrate` | **?** (Ambiguous) | `lemon_juice_concentrate` not in DB seed yet—ask Deemantha to add. |
| 2 | `Oregano` | `oregano` | **?** (Ambiguous) | `oregano` not in DB seed yet—ask Deemantha to add. |
| 2 | `Shortening` | `shortening` | **?** (Ambiguous) | `shortening` not in DB seed yet—ask Deemantha to add. |
| 1 | `Acesulfame potassium` | `acesulfame_potassium` | **?** (Ambiguous) | `acesulfame_potassium` not in DB seed yet—ask Deemantha to add. |
| 1 | `Barley Flour (0.1%)` | `barley_flour` | **?** (Ambiguous) | `barley_flour` not in DB seed yet—ask Deemantha to add. |
| 1 | `Cottonseed Oil` | `cottonseed_oil` | **?** (Ambiguous) | `cottonseed_oil` not in DB seed yet—ask Deemantha to add. |
| 1 | `Fructose` | `fructose` | **?** (Ambiguous) | `fructose` not in DB seed yet—ask Deemantha to add. |

---

## 4. Top `unmatched` Rows (`count >= 5`: 198 Phrases → 2,042 Mentions)

| Count | OCR Phrase | What to do | Why |
| ---: | :--- | :--- | :--- |
| 87 | `Cocoa-Solids` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 47 | `Niacin` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 43 | `lodized Salt` | Type `salt` → **✓** | OCR `I → l` typo for iodized salt (`salt`). |
| 42 | `MILK` | Type `cow_milk` → **✓** | Verify Sample OCR is dairy milk (not coconut/soy milk). |
| 39 | `Edible Vegetable Oil` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 33 | `VANILLA` | Type `vanilla_extract` → **✓** | Verify Sample OCR (`vanilla_extract` vs `vanillin`). |
| 31 | `folic acid*` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 31 | `Natural Flavor` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 29 | `SOY LECITHIN` | Type `e322_lecithin` → **✓** | Soy-derived lecithin (`e322_lecithin`). |
| 29 | `spices` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 29 | `VITAMINS` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 26 | `enzymes` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 25 | `Palm` | Type `palm_oil` → **✓** | Appears inside `Vegetable Oil (Palm)` (`palm_oil`). |
| 25 | `Starch` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 24 | `lodised Salt` | Type `salt` → **✓** | OCR `I → l` typo for iodised salt (`salt`). |
| 23 | `minerals` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 23 | `SPICES & CONDIMENTS` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 22 | `Liquid Glucose` | Type `glucose_syrup` → **✓** | Standard synonym for `glucose_syrup`. |
| 21 | `Yeast Extract` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 20 | `‘CONTAINS ADDED FLAVOURS` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 20 | `Iron` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 20 | `pork` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 19 | `reduced iron` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 18 | `Baking Soda` | Type `e500_sodium_carbonates` → **✓** | Sodium bicarbonate = E500 (`e500_sodium_carbonates`, not `baking_powder`). |
| 18 | `CHOCOLATE LIQUOR` | Type `cocoa_mass` → **✓** | `seed_ingredients.sql` defines `cocoa_mass` as chocolate liquor. |
| 18 | `VEGETABLE OIL` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 17 | `Wheat` | Type `wheat_grain` → **✓** | Check Sample OCR: `wheat_grain` for `Contains: Wheat`; `?` if cropped `Wheat Flour`. |
| 16 | `Corn (6%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 16 | `“Seasoning` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 16 | `thiamin mononitrate”` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 15 | `Autolyzed Yeast Extract` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 15 | `Edible Salt` | Type `salt` → **✓** | Standard culinary `salt`. |
| 15 | `From Soyabean` | Type `soybean` → **✓** | Check Sample OCR: if nested under `Lecithin (From Soyabean)`, approve `soybean`. |
| 15 | `gluten (38.5%)` | Type `vital_wheat_gluten` → **✓** | Verify Sample OCR; wheat gluten (`vital_wheat_gluten`). |
| 15 | `Malted Barley Flour` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 15 | `Modified Food Starch` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 15 | `Thiamin` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 14 | `flavour` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 14 | `NATURAL` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 13 | `~" CONTAINS GLUTEN` | Type `vital_wheat_gluten` → **✓** | Explicit gluten declaration (`vital_wheat_gluten` or `?`). |
| 13 | `Edible Vegetable Fat` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 13 | `Eggs (2.5%)` | Type `whole_egg` → **✓** | Whole egg (`whole_egg`). |
| 13 | `pyridoxine hydrochloride*` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 12 | `From Maize` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 12 | `SODIUM PHOSPHATE` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 11 | `Dates` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 11 | `From Milk` | Type `cow_milk` → **✓** | Dairy milk origin phrase (`cow_milk`); check context. |
| 11 | `Invert Sugar` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 11 | `Skim Milk` | Type `cow_milk` → **✓** | Liquid skim milk (`cow_milk`; distinct from `skim_milk_powder`). |
| 11 | `Vitamin B` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 10 | `Black Salt` | Type `salt` → **✓** | Culinary salt (`salt`), or `?` if distinguishing kala namak. |
| 10 | `Enzyme` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 10 | `Invert Syrup` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 10 | `niacinamide*` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 10 | `RAISINS` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 10 | `SOYA Lecithin` | Type `e322_lecithin` → **✓** | Soy-derived lecithin (`e322_lecithin`). |
| 9 | `ARTIFICIAL COLOR` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 9 | `caramel color` | Type `e150a_plain_caramel` → **✓** | Caramel colour (`e150a_plain_caramel`, or `?` if sulfite class unspecified). |
| 9 | `Coconut` | Verify Sample OCR (`coconut_milk` / `coconut_oil` / **?**) | Plain coconut could be flakes/meat (not in seed) vs milk/oil. |
| 9 | `CONTAINS ADDED FLAVOUR` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 9 | `Cumin Powder` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 9 | `DARK CHOCOLATE` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 9 | `Gram Meal (3%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 9 | `Hydrogenated Vegetable Fat` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 9 | `NATURE IDENTICAL AND ARTIFICIAL` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 9 | `OATS FLOUR` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 9 | `\ODIZED SALT` | Type `salt` → **✓** | OCR typo for iodized salt (`salt`). |
| 9 | `Vitamin C` | Type `e300_ascorbic_acid` → **✓** | Ascorbic acid = Vitamin C (`e300_ascorbic_acid`). |
| 8 | `And Artificial Flavouring Substances Vanilla` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 8 | `CARROT` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 8 | `CHOCOLATE` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 8 | `Corn Meal` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 8 | `DOUGH CONDITIONER` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 8 | `FERROUS SULFATE` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 8 | `FLAVOURING ‘` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 8 | `Hydrogenated Vegetable Oil` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 8 | `JAGGERY ~POWDER` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 8 | `Made From Corn` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 8 | `Natural Flavors` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 8 | `Sait` | Type `salt` → **✓** | OCR typo (`l → i`) for `salt`. |
| 8 | `Soy Protein` | Type `soy_protein_isolate` → **✓** | Check Sample OCR; if unspecified between isolate/concentrate, mark `?`. |
| 8 | `‘Turmeric Powder` | Type `turmeric` → **✓** | Ground turmeric (`turmeric`). |
| 7 | `and Preservative` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 7 | `Besan` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Black Pepper Powder` | Type `black_pepper` → **✓** | Ground black pepper (`black_pepper`). |
| 7 | `Cereal Extract 51%"` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Chocolate Chips` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `CORN GRITS` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `CULTURED MILK` | Type `buttermilk` → **✓** | Check Sample OCR; cultured milk / buttermilk (`buttermilk` or `yogurt` or `?`). |
| 7 | `E322 from Soya` | Type `e322_lecithin` → **✓** | Explicit E322 lecithin (`e322_lecithin`). |
| 7 | `Flour` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Herbs` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Hydrogenated` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 7 | `INS 1442` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `OATS` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Palmolein Oil` | Type `palm_olein` → **✓** | Liquid fraction of palm oil (`palm_olein`). |
| 7 | `Red Chilli Powder` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Rice (34%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Rice Meal (14%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Salt and Emulsifier` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 7 | `~ Spices and Condiments` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 7 | `Tomato` | **?** (or `tomato_paste` if paste) | Raw/dehydrated tomato not in seed; use `?` unless Sample OCR says paste. |
| 7 | `VEGETABLE COLOR` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `307b from soy` | Type `e307_alpha_tocopherol` → **✓** | Check Sample OCR; tocopherol E307 (`e307_alpha_tocopherol` or `e306_tocopherol_extract`). |
| 6 | `And Acidity Regulator` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `AND ADDED FLAVOUR` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `ARTIFICIAL` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `ARTIFICIAL FLAVOURING SUBSTANCES - VANILLA` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `Batter` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `blueberry. puree` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `BROWN RICE` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `CARAMEL` | Type `e150a_plain_caramel` → **✓** | Verify Sample OCR: if caramel colour → `e150a_plain_caramel`, if confectionery caramel → `?`. |
| 6 | `CHEESE CULTURE` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Choco Cream (36%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `DEXTROSE EMULSIFIER` | Type `dextrose` → **✓** | OCR merged `Dextrose` + `Emulsifier` header (`dextrose`, or `?`). |
| 6 | `Dried Onion` | Type `onion` → **✓** | Dehydrated onion (`onion`). |
| 6 | `Edible” Common Salt` | Type `salt` → **✓** | Common table `salt`. |
| 6 | `Ethyl Vanillin` | Type `vanillin` → **✓** | Synthetic vanilla compound (map to `vanillin` or `?`). |
| 6 | `Flavours` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `FOR FRESHNESS` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `Fructo-oligosaccharide` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Garlic Purée` | Type `garlic` → **✓** | Garlic puree (`garlic`). |
| 6 | `Gelatin` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Gelatine` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Ginger Powder` | Type `ginger` → **✓** | Ground ginger (`ginger`). |
| 6 | `INGREDIENTS Chicken Meat (53%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `IODISED SALT AND EMULSIFIER` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `LECITHIN OF SOYA ORIGIN` | Type `e322_lecithin` → **✓** | Explicit soya lecithin (`e322_lecithin`). |
| 6 | `Live Cultures` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Mango Pulp` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `MIXED-TOCOPHEROLS` | Type `e306_tocopherol_extract` → **✓** | Tocopherol-rich extract E306 (`e306_tocopherol_extract`). |
| 6 | `Natural and Artificial Flavors` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `organic brown sugar (4%)` | Type `brown_sugar` → **✓** | Brown sugar (`brown_sugar`). |
| 6 | `organic honey (10%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Pepper` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Permitted Bread Improvers` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `PERMITTED EMULSIFIERS` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `POLYDEXTROSE` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Potato` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `PRESERVED WITH MIXED TOCOPHEROLS` | Type `e306_tocopherol_extract` → **✓** | Antioxidant E306 (`e306_tocopherol_extract`). |
| 6 | `SUGAR COCOA SOLIDS` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Sunflower` | Type `sunflower_oil` → **✓** | Check Sample OCR (inside `Vegetable Oil (Sunflower)` → `sunflower_oil`, else `?`). |
| 6 | `Sunflower Lecithin` | Type `e322_lecithin` → **✓** | Sunflower-derived E322 (`e322_lecithin`). |
| 6 | `THIAMINE MONONITRATE` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 6 | `TO MAINTAIN FRESHNESS` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `USED AS A PRESERVATIVE` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 6 | `Vanilla Essence` | Type `vanilla_extract` → **✓** | Vanilla flavoring (`vanilla_extract`). |
| 6 | `vegetable fats and oils` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 6 | `Vit. BS` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 6 | `VITAMIN A PALMITATE` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 6 | `vitamin By` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 6 | `WHOLE GRAIN OATS` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `A B Vitamin` | **?** (Ambiguous) | Vitamin/mineral fortificant not in `entities.csv` yet. |
| 5 | `and/or Sunflower Oil` | Type `sunflower_oil` → **✓** | Check Sample OCR; `sunflower_oil` if unambiguous. |
| 5 | `and Vitamins` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 5 | `ARTIFICIAL FLAVOURING SUBSTANCES-COCOA & VANILLA` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 5 | `Breadcrumbs` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `CANOLA` | Type `canola_oil` → **✓** | Check Sample OCR (usually inside `Vegetable Oil (Canola)` → `canola_oil`). |
| 5 | `Carrots (1.15%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `CELERY` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Cereal Grains` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `CHOCO CHIPS (22%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `CINNAMON POWDER` | Type `cinnamon` → **✓** | Ground cinnamon (`cinnamon`). |
| 5 | `COCOA` | Type `cocoa_powder` → **✓** | Verify Sample OCR (`cocoa_powder` vs `cocoa_mass`). |
| 5 | `Concentrated Skim Milk` | Type `condensed_milk` → **✓** | Concentrated milk (`condensed_milk` or `?`). |
| 5 | `Corn Bran` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Dark Chocolate Chips (10.1%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Emulsifiers and Stabilizers` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 5 | `Flax Seeds` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Fortified Wheat Flour` | Type `wheat_flour` → **✓** | Enriched/fortified wheat flour (`wheat_flour`). |
| 5 | `GLYCERIN` | Type `e422_glycerol` → **✓** | Synonym for glycerol E422 (`e422_glycerol`). |
| 5 | `Glycerine` | Type `e422_glycerol` → **✓** | Synonym for glycerol E422 (`e422_glycerol`). |
| 5 | `GUM BASE` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `IODIZED SALT` | Type `salt` → **✓** | Iodized table salt (`salt`). |
| 5 | `MILK FAT` | Type `butter_oil` → **✓** | Anhydrous milk fat (`butter_oil`) or `?` if keeping distinct. |
| 5 | `mineral salts` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Mixed Spices` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Natural Flavourings` | **✕** (Reject) | Label boilerplate / header / multi-entity fragment, not a single ingredient. |
| 5 | `Natural Vanilla Extract` | Type `vanilla_extract` → **✓** | Matches `vanilla_extract`. |
| 5 | `NS 211` | Type `e211_sodium_benzoate` → **✓** | OCR missed `I` in `INS 211` (`e211_sodium_benzoate`). |
| 5 | `Orange` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `organic sunflower seeds (17.5%)` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `parsley` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Pepperoni` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Pineapple pulp` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `Potatoes` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `RAGI.. FLOUR` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
| 5 | `SKIMMED MILK` | Type `cow_milk` → **✓** | Liquid skimmed cow milk (`cow_milk`; distinct from `skim_milk_powder`). |
| 5 | `soy` | Type `soybean` → **✓** | Check Sample OCR (`Contains: Soy` allergen declaration → `soybean`). |
| 5 | `SOY SAUCE POWDER` | **?** (or `soy_sauce` if sauce) | Powdered soy sauce not separately seeded; check Sample OCR. |
| 5 | `TAURINE` | **?** (Ambiguous) | Amino acid/supplement not in `entities.csv` yet. |
| 5 | `tron` | **?** (Ambiguous) | OCR typo for `Iron` (fortificant not in `entities.csv`). |
| 5 | `Vanilla and Chocolate` | **✕** (Reject) | Multi-flavour fragment inside flavouring statement, not a single entity. |
| 5 | `Vegetable Glycerin` | Type `e422_glycerol` → **✓** | Plant-derived glycerol = E422 (`e422_glycerol`). |
| 5 | `Vitamin B2` | Type `e101_riboflavin` → **✓** | Vitamin B2 is Riboflavin (`e101_riboflavin` / E101). |
| 5 | `VITAMIN E SUPPLEMENT` | **?** (or `e307_alpha_tocopherol` / `e306_tocopherol_extract`) | Check Sample OCR; Vitamin E fortificant. |
| 5 | `Wheat Protein` | Type `vital_wheat_gluten` → **✓** *(or **?**)* | Check Sample OCR (`vital_wheat_gluten` for wheat protein/gluten). |
| 5 | `Zinc sulfate` | **?** (Ambiguous) | Not in `entities.csv` (or unspecified oil/flour/spice blend); verify Sample OCR. |
