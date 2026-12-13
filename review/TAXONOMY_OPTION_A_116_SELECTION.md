# Option A Taxonomy Freeze Selection — 116 Classes (Draft for Deemantha Sign-Off)

**Status:** Draft recommendation for Deemantha's final review and sign-off via `taxonomy_freeze_approval.html`.  
**Target Contract:** `kb.ingredients.slug` (model label) / `kb.ingredients.canonical_name` (display name).  
**Companion Draft CSV:** `review/taxonomy_freeze_draft_option_a_116.csv` (ready to load into `taxonomy_freeze_approval.html`).

## 1. Executive Summary

This Option A selection freezes **116 seed-backed classes** — squarely inside the **100–120 target range** and the HTML approval gate (**80–120**), while leaving **4 spare slots** if Deemantha wants to manually add any extra classes during final review.

| Metric | Blind Top-100 Shortlist | **Option A Selection (116)** | All Observed (179) |
|---|---:|---:|---:|
| Included model classes | 100 | **116** | 179 |
| Allergen-mapped classes | 27 | **54** (+27) | 61 |
| Major allergen groups covered | 8 / 10 (misses FISH, SHELLFISH) | **10 / 10 (100%)** | 10 / 10 |
| Elevated-concern additives (`concern >= 2`, non-allergen) | 7 | **14** (+7) | 17 |
| Standard additives (`concern == 1`) | 36 | **29** | 68 |
| Neutral ingredients | 30 | **19** | 33 |
| Reviewed annotations covered | 3,204 / 3,471 (92.31%) | **3,120 / 3,471 (89.89%)** | 3,471 / 3,471 (100.00%) |
| Unlearnable 1–2 row classes included | 0 | **0** | 19 (15 singletons) |
| Passes `taxonomy_freeze_approval.html` (80–120 gate) | Yes | **Yes (4 slots headroom)** | No |

## 2. Selection Strategy (Point-by-Point)

Instead of a blind frequency cutoff (which misses entire allergen families like **Fish** and **Shellfish**) or arbitrary manual cherry-picking, every class was selected using **7 transparent, rule-based criteria** grounded in FoodLence's database schema (`seed_additives.sql`, allergen mappings) and ML learnability:

1. **Strict Seed & Contract Alignment (Zero Proposals, Zero Renaming):** Only entities already seeded in `kb.ingredients` (`in_db_seed=true`) are eligible. All **101 `PROPOSED::`** entities remain inactive, and every label matches `kb.ingredients.slug` verbatim.

2. **Minimum Learnability Floor (`>= 3` Reviewed Rows):** No class with 0, 1, or 2 reviewed rows is included in the v1 classifier. Single-row classes cannot appear in both train and held-out test splits, and 1–2 row classes destabilize validation and depress macro-F1 (target `>= 0.85`). Excluded classes remain intact in the backend DB knowledge base and are handled by exact/trigram/semantic lookup until more reviewed OCR samples are collected.

3. **Tier 1 — Safety-First Allergen Coverage (54 classes):** Include **100% of learnable (`>= 3` rows) allergen sources and allergen-mapped additives** (`ingredient_type = allergen_source` or non-empty `allergen_groups`, such as `e322_lecithin`, `e223_sodium_metabisulfite`, `e222_sodium_hydrogen_sulfite`, `e150d_sulfite_ammonia_caramel`, `e481_sodium_stearoyl_lactylate`). This guarantees **all 10 major allergen groups** (`MILK`, `EGG`, `FISH`, `SHELLFISH`, `TREE_NUT`, `PEANUT`, `WHEAT`, `SOY`, `SESAME`, `SULFITE`) are represented in the classifier.

4. **Tier 2 — Elevated-Concern Additive Coverage (14 classes):** Cross-referenced every additive against the `concern_level` (`1 = low`, `2 = moderate/caution`, `3 = high/restricted`) defined in `knowledge_base_seed/seed_additives.sql`. Included **100% of learnable (`>= 3` rows) non-allergen additives with `concern_level >= 2`** — capturing EU-banned `e171_titanium_dioxide` (concern 3), synthetic azo dyes (`e110`, `e123`, `e129`), nitrites/nitrates (`e250`, `e251`), benzoates (`e211`), synthetic antioxidants (`e310`, `e319`, `e320`, `e321`), `e407_carrageenan`, `e160b_annatto`, and PKU-warning sweetener `e951_aspartame`.

5. **Tier 3 — High-Frequency Standard Additives (29 classes):** Among standard low-concern additives (`concern_level = 1`), applied a clean **`>= 10` reviewed rows** threshold. This retains the most common everyday E-numbers (e.g., `e330_citric_acid`, `e500_sodium_carbonates`, `e415_xanthan_gum`, `e621_monosodium_glutamate`, `e471`, `e300`, `e270`, `e440`, `e955_sucralose`) where OCR data is abundant and reliable.

6. **Tier 4 — High-Frequency Neutral Ingredients (19 classes):** Among safe neutral ingredients (`ingredient_type = neutral`), applied a higher **`>= 20` reviewed rows** threshold. Including frequent safe staples (`salt`, `water`, `maltodextrin`, `palm_oil`, `cocoa_butter`, `corn_starch`, `yeast`, etc.) gives the model strong negative/safe class discrimination so everyday ingredients are not misclassified as allergens, while freeing 11 slots from lower-frequency spices/sugars (`ginger`, `cinnamon`, `turmeric`, `vanillin`, etc.) to fund safety-critical allergen and concern-2 additive coverage.

7. **Non-Destructive Deferral & Headroom Buffer:** All **207 excluded seeded rows** (63 lower-frequency observed + 144 zero-example seeded rows) are **deferred from v1 classifier training only** — never deleted from PostgreSQL. Stopping at **116** (rather than 120) preserves **4 optional override slots** for Deemantha during final UI review without breaching the 120-class export ceiling.

### Allergen Group Coverage Across Tier 1 (10 / 10 Groups)

| Allergen Group | Included Classes (Tier 1) |
|---|---:|
| `MILK` | 19 |
| `WHEAT` | 12 |
| `SOY` | 6 |
| `EGG` | 4 |
| `TREE_NUT` | 4 |
| `PEANUT` | 3 |
| `SULFITE` | 3 |
| `SHELLFISH` | 2 |
| `FISH` | 1 |
| `SESAME` | 1 |

## 3. Complete List of 116 Included Classes

### Tier 1 — Allergen Sources & Allergen-Mapped Additives (54 classes)

Rule: `ingredient_type == allergen_source` OR non-empty `allergen_groups`, AND `reviewed_training_rows >= 3`.

| # | Rank | Model Slug (`kb.ingredients.slug`) | Canonical Name | Reviewed Rows | Type | Allergen Groups | E-Number | Top-100? |
|---:|---:|---|---|---:|---|---|---|---|
| 1 | 2 | `wheat_flour` | Wheat Flour | 271 | allergen_source | WHEAT | — | Yes |
| 2 | 3 | `e322_lecithin` | Lecithin | 156 | additive | EGG, SOY | E322 | Yes |
| 3 | 7 | `cow_milk` | Cow Milk | 77 | allergen_source | MILK | — | Yes |
| 4 | 15 | `almond` | Almond | 45 | allergen_source | TREE_NUT | — | Yes |
| 5 | 21 | `butter` | Butter | 38 | allergen_source | MILK | — | Yes |
| 6 | 22 | `soybean` | Soybean | 36 | allergen_source | SOY | — | Yes |
| 7 | 23 | `whey` | Whey | 35 | allergen_source | MILK | — | Yes |
| 8 | 27 | `vital_wheat_gluten` | Vital Wheat Gluten | 33 | allergen_source | WHEAT | — | Yes |
| 9 | 37 | `skim_milk_powder` | Skim Milk Powder | 24 | allergen_source | MILK | — | Yes |
| 10 | 44 | `cream` | Cream | 20 | allergen_source | MILK | — | Yes |
| 11 | 46 | `soy_protein_isolate` | Soy Protein Isolate | 20 | allergen_source | SOY | — | Yes |
| 12 | 49 | `e223_sodium_metabisulfite` | Sodium Metabisulfite | 18 | additive | SULFITE | E223 | Yes |
| 13 | 56 | `wheat_grain` | Wheat Grain | 17 | allergen_source | WHEAT | — | Yes |
| 14 | 57 | `cashew` | Cashew | 16 | allergen_source | TREE_NUT | — | Yes |
| 15 | 58 | `cheddar_cheese` | Cheddar Cheese | 16 | allergen_source | MILK | — | Yes |
| 16 | 61 | `whole_egg` | Whole Egg | 16 | allergen_source | EGG | — | Yes |
| 17 | 64 | `wheat_bran` | Wheat Bran | 15 | allergen_source | WHEAT | — | Yes |
| 18 | 71 | `peanut` | Peanut | 13 | allergen_source | PEANUT | — | Yes |
| 19 | 73 | `whey_protein_concentrate` | Whey Protein Concentrate | 13 | allergen_source | MILK | — | Yes |
| 20 | 75 | `barley` | Barley | 11 | allergen_source | WHEAT | — | Yes |
| 21 | 76 | `buttermilk` | Buttermilk | 11 | allergen_source | MILK | — | Yes |
| 22 | 78 | `e150d_sulfite_ammonia_caramel` | Sulfite Ammonia Caramel | 11 | additive | SULFITE | E150d | Yes |
| 23 | 89 | `ghee` | Ghee | 8 | allergen_source | MILK | — | Yes |
| 24 | 90 | `malt_extract` | Malt Extract | 8 | allergen_source | WHEAT | — | Yes |
| 25 | 91 | `cheese` | Cheese | 7 | allergen_source | MILK | — | Yes |
| 26 | 98 | `hazelnut` | Hazelnut | 7 | allergen_source | TREE_NUT | — | Yes |
| 27 | 99 | `sesame_oil` | Sesame Oil | 7 | allergen_source | SESAME | — | Yes |
| 28 | 101 | `condensed_milk` | Condensed Milk | 6 | allergen_source | MILK | — | **Pulled in** |
| 29 | 109 | `lactose` | Lactose | 6 | allergen_source | MILK | — | **Pulled in** |
| 30 | 111 | `butter_oil` | Butter Oil | 5 | allergen_source | MILK | — | **Pulled in** |
| 31 | 115 | `e222_sodium_hydrogen_sulfite` | Sodium Hydrogen Sulfite | 5 | additive | SULFITE | E222 | **Pulled in** |
| 32 | 120 | `walnut` | Walnut | 5 | allergen_source | TREE_NUT | — | **Pulled in** |
| 33 | 121 | `wheat_starch` | Wheat Starch | 5 | allergen_source | WHEAT | — | **Pulled in** |
| 34 | 128 | `milk_powder` | Milk Powder | 4 | allergen_source | MILK | — | **Pulled in** |
| 35 | 129 | `semolina` | Semolina | 4 | allergen_source | WHEAT | — | **Pulled in** |
| 36 | 130 | `soy_protein_concentrate` | Soy Protein Concentrate | 4 | allergen_source | SOY | — | **Pulled in** |
| 37 | 131 | `soy_sauce` | Soy Sauce | 4 | allergen_source | SOY | — | **Pulled in** |
| 38 | 132 | `wheat_germ` | Wheat Germ | 4 | allergen_source | WHEAT | — | **Pulled in** |
| 39 | 133 | `whole_milk_powder` | Whole Milk Powder | 4 | allergen_source | MILK | — | **Pulled in** |
| 40 | 134 | `all_purpose_flour` | All-Purpose Flour | 3 | allergen_source | WHEAT | — | **Pulled in** |
| 41 | 143 | `e481_sodium_stearoyl_lactylate` | Sodium Stearoyl Lactylate | 3 | additive | MILK | E481 | **Pulled in** |
| 42 | 147 | `egg_powder` | Egg Powder | 3 | allergen_source | EGG | — | **Pulled in** |
| 43 | 148 | `egg_yolk` | Egg Yolk | 3 | allergen_source | EGG | — | **Pulled in** |
| 44 | 150 | `malt` | Malt | 3 | allergen_source | WHEAT | — | **Pulled in** |
| 45 | 151 | `parmesan_cheese` | Parmesan Cheese | 3 | allergen_source | MILK | — | **Pulled in** |
| 46 | 152 | `peanut_butter` | Peanut Butter | 3 | allergen_source | PEANUT | — | **Pulled in** |
| 47 | 153 | `peanut_oil` | Peanut Oil | 3 | allergen_source | PEANUT | — | **Pulled in** |
| 48 | 154 | `rye` | Rye | 3 | allergen_source | WHEAT | — | **Pulled in** |
| 49 | 155 | `salmon` | Salmon | 3 | allergen_source | FISH | — | **Pulled in** |
| 50 | 156 | `shrimp` | Shrimp | 3 | allergen_source | SHELLFISH | — | **Pulled in** |
| 51 | 157 | `sour_cream` | Sour Cream | 3 | allergen_source | MILK | — | **Pulled in** |
| 52 | 158 | `squid` | Squid | 3 | allergen_source | SHELLFISH | — | **Pulled in** |
| 53 | 159 | `textured_vegetable_protein` | Textured Vegetable Protein | 3 | allergen_source | SOY | — | **Pulled in** |
| 54 | 160 | `whey_protein_isolate` | Whey Protein Isolate | 3 | allergen_source | MILK | — | **Pulled in** |

### Tier 2 — Elevated-Concern Non-Allergen Additives (14 classes)

Rule: `ingredient_type == additive` (non-allergen), DB `concern_level >= 2`, AND `reviewed_training_rows >= 3`.

| # | Rank | Model Slug (`kb.ingredients.slug`) | Canonical Name | Reviewed Rows | E-Number | DB Concern | Category | Top-100? |
|---:|---:|---|---|---:|---|---:|---|---|
| 1 | 33 | `e211_sodium_benzoate` | Sodium Benzoate | 26 | E211 | 2 | PRESERVATIVE | Yes |
| 2 | 40 | `e320_bha` | BHA | 23 | E320 | 2 | ANTIOXIDANT | Yes |
| 3 | 79 | `e321_bht` | BHT | 11 | E321 | 2 | ANTIOXIDANT | Yes |
| 4 | 84 | `e250_sodium_nitrite` | Sodium Nitrite | 9 | E250 | 2 | PRESERVATIVE | Yes |
| 5 | 93 | `e160b_annatto` | Annatto | 7 | E160b | 2 | COLOUR | Yes |
| 6 | 94 | `e171_titanium_dioxide` | Titanium Dioxide | 7 | E171 | 3 | COLOUR | Yes |
| 7 | 97 | `e951_aspartame` | Aspartame | 7 | E951 | 2 | SWEETENER | Yes |
| 8 | 113 | `e110_sunset_yellow` | Sunset Yellow FCF | 5 | E110 | 2 | COLOUR | **Pulled in** |
| 9 | 116 | `e407_carrageenan` | Carrageenan | 5 | E407 | 2 | STABILISER | **Pulled in** |
| 10 | 123 | `e310_propyl_gallate` | Propyl Gallate | 4 | E310 | 2 | ANTIOXIDANT | **Pulled in** |
| 11 | 135 | `e123_amaranth` | Amaranth | 3 | E123 | 2 | COLOUR | **Pulled in** |
| 12 | 136 | `e129_allura_red` | Allura Red AC | 3 | E129 | 2 | COLOUR | **Pulled in** |
| 13 | 139 | `e251_sodium_nitrate` | Sodium Nitrate | 3 | E251 | 2 | PRESERVATIVE | **Pulled in** |
| 14 | 140 | `e319_tbhq` | TBHQ | 3 | E319 | 2 | ANTIOXIDANT | **Pulled in** |

### Tier 3 — High-Frequency Standard Additives (29 classes)

Rule: `ingredient_type == additive` (non-allergen), DB `concern_level == 1`, AND `reviewed_training_rows >= 10`.

| # | Rank | Model Slug (`kb.ingredients.slug`) | Canonical Name | Reviewed Rows | E-Number | DB Concern | Category | Top-100? |
|---:|---:|---|---|---:|---|---:|---|---|
| 1 | 5 | `e330_citric_acid` | Citric Acid | 108 | E330 | 1 | ACIDITY_REGULATOR | Yes |
| 2 | 6 | `e500_sodium_carbonates` | Sodium Carbonates | 99 | E500 | 1 | RAISING_AGENT | Yes |
| 3 | 16 | `e170_calcium_carbonate` | Calcium Carbonate | 45 | E170 | 1 | COLOUR | Yes |
| 4 | 18 | `e415_xanthan_gum` | Xanthan Gum | 44 | E415 | 1 | THICKENER | Yes |
| 5 | 19 | `e503_ammonium_carbonates` | Ammonium Carbonates | 41 | E503 | 1 | RAISING_AGENT | Yes |
| 6 | 20 | `e101_riboflavin` | Riboflavin | 40 | E101 | 1 | COLOUR | Yes |
| 7 | 25 | `e621_monosodium_glutamate` | Monosodium Glutamate | 34 | E621 | 1 | FLAVOUR_ENHANCER | Yes |
| 8 | 26 | `e471_mono_and_diglycerides` | Mono- and Diglycerides of Fatty Acids | 33 | E471 | 1 | EMULSIFIER | Yes |
| 9 | 28 | `e300_ascorbic_acid` | Ascorbic Acid | 31 | E300 | 1 | ANTIOXIDANT | Yes |
| 10 | 34 | `e270_lactic_acid` | Lactic Acid | 26 | E270 | 1 | PRESERVATIVE | Yes |
| 11 | 35 | `e476_pgpr` | Polyglycerol Polyricinoleate | 25 | E476 | 1 | EMULSIFIER | Yes |
| 12 | 41 | `e422_glycerol` | Glycerol | 22 | E422 | 1 | EMULSIFIER | Yes |
| 13 | 42 | `e150a_plain_caramel` | Plain Caramel | 21 | E150a | 1 | COLOUR | Yes |
| 14 | 45 | `e440_pectin` | Pectin | 20 | E440 | 1 | THICKENER | Yes |
| 15 | 48 | `e160c_paprika_extract` | Paprika Extract | 18 | E160c | 1 | COLOUR | Yes |
| 16 | 50 | `e260_acetic_acid` | Acetic Acid | 18 | E260 | 1 | PRESERVATIVE | Yes |
| 17 | 53 | `e307_alpha_tocopherol` | Alpha-tocopherol | 17 | E307 | 1 | ANTIOXIDANT | Yes |
| 18 | 54 | `e331_sodium_citrate` | Sodium Citrate | 17 | E331 | 1 | ACIDITY_REGULATOR | Yes |
| 19 | 55 | `e631_disodium_inosinate` | Disodium Inosinate | 17 | E631 | 1 | FLAVOUR_ENHANCER | Yes |
| 20 | 62 | `e508_potassium_chloride` | Potassium Chloride | 15 | E508 | 1 | FLAVOUR_ENHANCER | Yes |
| 21 | 65 | `e450_diphosphates` | Diphosphates | 14 | E450 | 1 | STABILISER | Yes |
| 22 | 68 | `e202_potassium_sorbate` | Potassium Sorbate | 13 | E202 | 1 | PRESERVATIVE | Yes |
| 23 | 69 | `e306_tocopherol_extract` | Tocopherol-rich Extract | 13 | E306 | 1 | ANTIOXIDANT | Yes |
| 24 | 70 | `e965_maltitol` | Maltitol | 13 | E965 | 1 | SWEETENER | Yes |
| 25 | 74 | `e627_disodium_guanylate` | Disodium Guanylate | 12 | E627 | 1 | FLAVOUR_ENHANCER | Yes |
| 26 | 80 | `e420_sorbitol` | Sorbitol | 11 | E420 | 1 | SWEETENER | Yes |
| 27 | 81 | `e472e_datem` | DATEM | 10 | E472e | 1 | EMULSIFIER | Yes |
| 28 | 82 | `e551_silicon_dioxide` | Silicon Dioxide | 10 | E551 | 1 | STABILISER | Yes |
| 29 | 83 | `e955_sucralose` | Sucralose | 10 | E955 | 1 | SWEETENER | Yes |

### Tier 4 — High-Frequency Neutral Ingredients (19 classes)

Rule: `ingredient_type == neutral` AND `reviewed_training_rows >= 20`.

| # | Rank | Model Slug (`kb.ingredients.slug`) | Canonical Name | Reviewed Rows | Type | Allergen Groups | E-Number | Top-100? |
|---:|---:|---|---|---:|---|---|---|---|
| 1 | 1 | `salt` | Salt | 339 | neutral | — | — | Yes |
| 2 | 4 | `water` | Water | 128 | neutral | — | — | Yes |
| 3 | 8 | `maltodextrin` | Maltodextrin | 62 | neutral | — | — | Yes |
| 4 | 9 | `cocoa_butter` | Cocoa Butter | 60 | neutral | — | — | Yes |
| 5 | 10 | `palm_oil` | Palm Oil | 60 | neutral | — | — | Yes |
| 6 | 11 | `onion` | Onion | 58 | neutral | — | — | Yes |
| 7 | 12 | `garlic` | Garlic | 56 | neutral | — | — | Yes |
| 8 | 13 | `palm_olein` | Palm Olein | 55 | neutral | — | — | Yes |
| 9 | 14 | `vanilla_extract` | Vanilla Extract | 53 | neutral | — | — | Yes |
| 10 | 17 | `dextrose` | Dextrose | 44 | neutral | — | — | Yes |
| 11 | 24 | `corn_starch` | Corn Starch | 34 | neutral | — | — | Yes |
| 12 | 29 | `yeast` | Yeast | 31 | neutral | — | — | Yes |
| 13 | 30 | `cocoa_powder` | Cocoa Powder | 30 | neutral | — | — | Yes |
| 14 | 31 | `glucose_syrup` | Glucose Syrup | 29 | neutral | — | — | Yes |
| 15 | 32 | `sunflower_oil` | Sunflower Oil | 28 | neutral | — | — | Yes |
| 16 | 36 | `rice_flour` | Rice Flour | 24 | neutral | — | — | Yes |
| 17 | 38 | `canola_oil` | Canola Oil | 23 | neutral | — | — | Yes |
| 18 | 39 | `cocoa_mass` | Cocoa Mass | 23 | neutral | — | — | Yes |
| 19 | 43 | `baking_powder` | Baking Powder | 20 | neutral | — | — | Yes |

## 4. Exact Swaps Compared to the Blind Top-100 Shortlist

Compared to blindly picking the Top 100 by frequency, Option A **keeps 82 of the Top 100**, **pulls in 34 safety/concern classes from ranks 101–179**, and **swaps out 18 lower-priority Top-100 classes**.

### Pulled IN from Ranks 101–179 (34 classes)

| Rank | Model Slug | Canonical Name | Rows | Why Pulled In |
|---:|---|---|---:|---|
| 101 | `condensed_milk` | Condensed Milk | 6 | Tier 1 Allergen (MILK) |
| 109 | `lactose` | Lactose | 6 | Tier 1 Allergen (MILK) |
| 111 | `butter_oil` | Butter Oil | 5 | Tier 1 Allergen (MILK) |
| 113 | `e110_sunset_yellow` | Sunset Yellow FCF | 5 | Tier 2 Additive (concern=2, E110) |
| 115 | `e222_sodium_hydrogen_sulfite` | Sodium Hydrogen Sulfite | 5 | Tier 1 Allergen (SULFITE) |
| 116 | `e407_carrageenan` | Carrageenan | 5 | Tier 2 Additive (concern=2, E407) |
| 120 | `walnut` | Walnut | 5 | Tier 1 Allergen (TREE_NUT) |
| 121 | `wheat_starch` | Wheat Starch | 5 | Tier 1 Allergen (WHEAT) |
| 123 | `e310_propyl_gallate` | Propyl Gallate | 4 | Tier 2 Additive (concern=2, E310) |
| 128 | `milk_powder` | Milk Powder | 4 | Tier 1 Allergen (MILK) |
| 129 | `semolina` | Semolina | 4 | Tier 1 Allergen (WHEAT) |
| 130 | `soy_protein_concentrate` | Soy Protein Concentrate | 4 | Tier 1 Allergen (SOY) |
| 131 | `soy_sauce` | Soy Sauce | 4 | Tier 1 Allergen (SOY) |
| 132 | `wheat_germ` | Wheat Germ | 4 | Tier 1 Allergen (WHEAT) |
| 133 | `whole_milk_powder` | Whole Milk Powder | 4 | Tier 1 Allergen (MILK) |
| 134 | `all_purpose_flour` | All-Purpose Flour | 3 | Tier 1 Allergen (WHEAT) |
| 135 | `e123_amaranth` | Amaranth | 3 | Tier 2 Additive (concern=2, E123) |
| 136 | `e129_allura_red` | Allura Red AC | 3 | Tier 2 Additive (concern=2, E129) |
| 139 | `e251_sodium_nitrate` | Sodium Nitrate | 3 | Tier 2 Additive (concern=2, E251) |
| 140 | `e319_tbhq` | TBHQ | 3 | Tier 2 Additive (concern=2, E319) |
| 143 | `e481_sodium_stearoyl_lactylate` | Sodium Stearoyl Lactylate | 3 | Tier 1 Allergen (MILK) |
| 147 | `egg_powder` | Egg Powder | 3 | Tier 1 Allergen (EGG) |
| 148 | `egg_yolk` | Egg Yolk | 3 | Tier 1 Allergen (EGG) |
| 150 | `malt` | Malt | 3 | Tier 1 Allergen (WHEAT) |
| 151 | `parmesan_cheese` | Parmesan Cheese | 3 | Tier 1 Allergen (MILK) |
| 152 | `peanut_butter` | Peanut Butter | 3 | Tier 1 Allergen (PEANUT) |
| 153 | `peanut_oil` | Peanut Oil | 3 | Tier 1 Allergen (PEANUT) |
| 154 | `rye` | Rye | 3 | Tier 1 Allergen (WHEAT) |
| 155 | `salmon` | Salmon | 3 | Tier 1 Allergen (FISH) |
| 156 | `shrimp` | Shrimp | 3 | Tier 1 Allergen (SHELLFISH) |
| 157 | `sour_cream` | Sour Cream | 3 | Tier 1 Allergen (MILK) |
| 158 | `squid` | Squid | 3 | Tier 1 Allergen (SHELLFISH) |
| 159 | `textured_vegetable_protein` | Textured Vegetable Protein | 3 | Tier 1 Allergen (SOY) |
| 160 | `whey_protein_isolate` | Whey Protein Isolate | 3 | Tier 1 Allergen (MILK) |

### Swapped OUT from Top-100 (18 classes)

| Rank | Model Slug | Canonical Name | Rows | Type | Why Swapped Out |
|---:|---|---|---:|---|---|
| 47 | `brown_sugar` | Brown Sugar | 18 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 51 | `ginger` | Ginger | 18 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 52 | `black_pepper` | Black Pepper | 17 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 59 | `cinnamon` | Cinnamon | 16 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 60 | `tomato_paste` | Tomato Paste | 16 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 63 | `turmeric` | Turmeric | 15 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 66 | `tapioca_starch` | Tapioca Starch | 14 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 67 | `cane_sugar` | Cane Sugar | 13 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 72 | `vinegar` | Vinegar | 13 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 77 | `coconut_oil` | Coconut Oil | 11 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |
| 85 | `e200_sorbic_acid` | Sorbic Acid | 8 | additive | Standard concern=1 additive < 10 rows (E200) |
| 86 | `e234_nisin` | Nisin | 8 | additive | Standard concern=1 additive < 10 rows (E234) |
| 87 | `e304_ascorbyl_palmitate` | Ascorbyl Palmitate | 8 | additive | Standard concern=1 additive < 10 rows (E304) |
| 88 | `e414_gum_arabic` | Gum Arabic | 8 | additive | Standard concern=1 additive < 10 rows (E414) |
| 92 | `e150c_ammonia_caramel` | Ammonia Caramel | 7 | additive | Standard concern=1 additive < 10 rows (E150c) |
| 95 | `e301_sodium_ascorbate` | Sodium Ascorbate | 7 | additive | Standard concern=1 additive < 10 rows (E301) |
| 96 | `e334_tartaric_acid` | Tartaric Acid | 7 | additive | Standard concern=1 additive < 10 rows (E334) |
| 100 | `vanillin` | Vanillin | 7 | neutral | Neutral ingredient < 20 rows (safe staple; non-allergen) |

## 5. Summary of Excluded / Deferred Rows

None of these rows are deleted from PostgreSQL — they simply stay outside the v1 116-class DistilBERT head until additional reviewed examples are collected for v2:

- **7 Low-Count Allergens (`< 3` rows — defer to v2 & collect more samples):** `mozzarella_cheese` (2), `soy_flour` (2), `almond_flour` (1), `e224_potassium_metabisulfite` (1), `mackerel` (1), `sesame_seed` (1), `sodium_caseinate` (1)

- **3 Low-Count Concern-2 Additives (`< 3` rows):** `e122_carmoisine` (2), `e124_ponceau_4r` (1), `e151_brilliant_black` (1)

- **39 Lower-Frequency Standard Additives (`concern = 1`, `< 10` rows):** e.g., `e200_sorbic_acid` (8) down to `e509_calcium_chloride` (1).

- **14 Lower-Frequency Neutral Ingredients (`< 20` rows):** e.g., `brown_sugar` (18), `ginger` (18), `black_pepper` (17) down to `high_fructose_corn_syrup` (3).

- **144 Unobserved Seeded Entities (`0` reviewed rows):** Retained in backend DB; excluded from v1 training.

- **101 `PROPOSED::` Rows:** Remain completely inactive until reviewed and added to the authoritative seed.

> [!TIP]
> **4 Optional Spare Slots (116 → up to 120):** Because the HTML approval tool allows up to **120** classes, you have 4 free slots if you want to manually include any personal favorites in the UI — for example, `e200_sorbic_acid` (8 rows), `e414_gum_arabic` (8 rows), `brown_sugar` (18 rows), or `mozzarella_cheese` (2 rows, MILK).

## 6. How to Sign Off & Export in 2 Minutes

1. Open `review/taxonomy_freeze_approval.html` in your browser.

2. Click **Load taxonomy_freeze_review.csv** and choose **`review/taxonomy_freeze_draft_option_a_116.csv`**.

3. Review the pre-filled Include (116) / Exclude (207) decisions and notes; adjust any class if needed (keeping total Include between 80 and 120).

4. Enter your reviewer name (`S.K.P.H. Deemantha`), today's date, select **`kb.ingredients.slug (current backend contract)`**, and tick both confirmation checkboxes.

5. Click **Download approved freeze CSV + JSON** to generate `taxonomy_freeze_review_approved.csv` and `taxonomy_freeze_approval.json`, then commit both into `review/`.

6. Confirm the **augmentation target `N` per approved class** (recommended: **minimum 30–50 augmented training variants per included class**, with extra real OCR collection prioritized for the 3-row classes) when handing off to Rashmika.
