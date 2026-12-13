# Taxonomy include/exclude recommendation for Deemantha

**Status: recommendation only; Deemantha must make and record the final freeze decision.** This file does not activate, remove, rename, or remap any class.

## Recommendation at a glance

For the OCR taxonomy candidate set, I recommend retaining every seeded class that already has reviewed examples (**179 observed classes**) rather than forcing the list down to 100 and discarding labeled data. This is a taxonomy recommendation, not a claim that the current model can predict every class: 15 of these classes currently have no train rows and need more reviewed examples before they are learnable. Keep classes that have no reviewed examples in the backend knowledge base, but exclude them from the current classifier until reviewed training examples exist. Keep proposals inactive.

This conflicts with the planning target of about 100 classes. The data also shows why a blind top-100 cutoff is risky: among the 79 observed classes below the frequency cutoff, **31 are allergen sources and 45 are additives** (one class has additive type and an allergen mapping); only three are neutral. The prior requirement to prioritize observed allergen sources and E-number additives implies at least **146 observed classes** (55 allergen sources + 91 additives), before adding neutral classes. Deemantha should decide whether to raise the target or explicitly defer some observed allergen/additive classes.

## What to include

1. **Taxonomy recommendation:** retain all 179 seed-backed classes appearing in reviewed annotations as candidates. Every one of these labels matches a seeded `slug`; do not convert canonical names or aliases into model labels. Separately, only 164 currently have training examples.
2. **If the class target is a hard 100:** use the top-100 list below only as a frequency-first candidate set. Review it for allergen and additive coverage and swap classes where Deemantha judges a lower-frequency class more important.
3. **For the taxonomy but not the current model:** retain the other 144 seeded classes with zero reviewed training rows in the backend dictionary. Add them to the model only after obtaining reviewed examples.

## What to exclude or defer

- **Exclude from active model labels:** all 101 `PROPOSED::` entities. They are not in the seed and must stay inactive until Deemantha adds/approves them.
- **Defer from current model training:** the 144 seeded entities with zero reviewed examples. Do not delete them from the backend knowledge base.
- **Do not automatically exclude** the 79 lower-frequency observed classes below. They include many allergen-source and additive labels. Deemantha should approve specific exclusions if the roughly-100 limit is mandatory.
- **Do not merge distinct substances** just to reduce class count (for example, chemically or functionally different entities). Any consolidation needs an authoritative mapping and annotation rework.

## Contract that must be confirmed

The checked-in backend schema and its integration guide define `kb.ingredients.slug` as the classifier label and `canonical_name` as its human-readable name. There is no `Ingredients.standard_name` column in the checked-in schema. Deemantha should confirm whether the responsibility?s ?standard_name? means `canonical_name`, or provide the intended schema. Do not export an approved taxonomy until this is resolved.

## Top 100 frequency candidates (100)

These are sorted by reviewed annotation count. A star in the browser UI is a shortlist marker, not an approval. The roster CSV includes aliases, allergen groups, E-numbers, and the blank reviewer fields.

| Rank | Model slug | Canonical name | Reviewed rows | Type | Allergen groups | E-number |
|---:|---|---|---:|---|---|---|
| 1 | `salt` | Salt | 339 | Neutral | ? | ? |
| 2 | `wheat_flour` | Wheat Flour | 271 | Allergen source | WHEAT | ? |
| 3 | `e322_lecithin` | Lecithin | 156 | Additive | EGG, SOY | E322 |
| 4 | `water` | Water | 128 | Neutral | ? | ? |
| 5 | `e330_citric_acid` | Citric Acid | 108 | Additive | ? | E330 |
| 6 | `e500_sodium_carbonates` | Sodium Carbonates | 99 | Additive | ? | E500 |
| 7 | `cow_milk` | Cow Milk | 77 | Allergen source | MILK | ? |
| 8 | `maltodextrin` | Maltodextrin | 62 | Neutral | ? | ? |
| 9 | `cocoa_butter` | Cocoa Butter | 60 | Neutral | ? | ? |
| 10 | `palm_oil` | Palm Oil | 60 | Neutral | ? | ? |
| 11 | `onion` | Onion | 58 | Neutral | ? | ? |
| 12 | `garlic` | Garlic | 56 | Neutral | ? | ? |
| 13 | `palm_olein` | Palm Olein | 55 | Neutral | ? | ? |
| 14 | `vanilla_extract` | Vanilla Extract | 53 | Neutral | ? | ? |
| 15 | `almond` | Almond | 45 | Allergen source | TREE_NUT | ? |
| 16 | `e170_calcium_carbonate` | Calcium Carbonate | 45 | Additive | ? | E170 |
| 17 | `dextrose` | Dextrose | 44 | Neutral | ? | ? |
| 18 | `e415_xanthan_gum` | Xanthan Gum | 44 | Additive | ? | E415 |
| 19 | `e503_ammonium_carbonates` | Ammonium Carbonates | 41 | Additive | ? | E503 |
| 20 | `e101_riboflavin` | Riboflavin | 40 | Additive | ? | E101 |
| 21 | `butter` | Butter | 38 | Allergen source | MILK | ? |
| 22 | `soybean` | Soybean | 36 | Allergen source | SOY | ? |
| 23 | `whey` | Whey | 35 | Allergen source | MILK | ? |
| 24 | `corn_starch` | Corn Starch | 34 | Neutral | ? | ? |
| 25 | `e621_monosodium_glutamate` | Monosodium Glutamate | 34 | Additive | ? | E621 |
| 26 | `e471_mono_and_diglycerides` | Mono- and Diglycerides of Fatty Acids | 33 | Additive | ? | E471 |
| 27 | `vital_wheat_gluten` | Vital Wheat Gluten | 33 | Allergen source | WHEAT | ? |
| 28 | `e300_ascorbic_acid` | Ascorbic Acid | 31 | Additive | ? | E300 |
| 29 | `yeast` | Yeast | 31 | Neutral | ? | ? |
| 30 | `cocoa_powder` | Cocoa Powder | 30 | Neutral | ? | ? |
| 31 | `glucose_syrup` | Glucose Syrup | 29 | Neutral | ? | ? |
| 32 | `sunflower_oil` | Sunflower Oil | 28 | Neutral | ? | ? |
| 33 | `e211_sodium_benzoate` | Sodium Benzoate | 26 | Additive | ? | E211 |
| 34 | `e270_lactic_acid` | Lactic Acid | 26 | Additive | ? | E270 |
| 35 | `e476_pgpr` | Polyglycerol Polyricinoleate | 25 | Additive | ? | E476 |
| 36 | `rice_flour` | Rice Flour | 24 | Neutral | ? | ? |
| 37 | `skim_milk_powder` | Skim Milk Powder | 24 | Allergen source | MILK | ? |
| 38 | `canola_oil` | Canola Oil | 23 | Neutral | ? | ? |
| 39 | `cocoa_mass` | Cocoa Mass | 23 | Neutral | ? | ? |
| 40 | `e320_bha` | BHA | 23 | Additive | ? | E320 |
| 41 | `e422_glycerol` | Glycerol | 22 | Additive | ? | E422 |
| 42 | `e150a_plain_caramel` | Plain Caramel | 21 | Additive | ? | E150a |
| 43 | `baking_powder` | Baking Powder | 20 | Neutral | ? | ? |
| 44 | `cream` | Cream | 20 | Allergen source | MILK | ? |
| 45 | `e440_pectin` | Pectin | 20 | Additive | ? | E440 |
| 46 | `soy_protein_isolate` | Soy Protein Isolate | 20 | Allergen source | SOY | ? |
| 47 | `brown_sugar` | Brown Sugar | 18 | Neutral | ? | ? |
| 48 | `e160c_paprika_extract` | Paprika Extract | 18 | Additive | ? | E160c |
| 49 | `e223_sodium_metabisulfite` | Sodium Metabisulfite | 18 | Additive | SULFITE | E223 |
| 50 | `e260_acetic_acid` | Acetic Acid | 18 | Additive | ? | E260 |
| 51 | `ginger` | Ginger | 18 | Neutral | ? | ? |
| 52 | `black_pepper` | Black Pepper | 17 | Neutral | ? | ? |
| 53 | `e307_alpha_tocopherol` | Alpha-tocopherol | 17 | Additive | ? | E307 |
| 54 | `e331_sodium_citrate` | Sodium Citrate | 17 | Additive | ? | E331 |
| 55 | `e631_disodium_inosinate` | Disodium Inosinate | 17 | Additive | ? | E631 |
| 56 | `wheat_grain` | Wheat Grain | 17 | Allergen source | WHEAT | ? |
| 57 | `cashew` | Cashew | 16 | Allergen source | TREE_NUT | ? |
| 58 | `cheddar_cheese` | Cheddar Cheese | 16 | Allergen source | MILK | ? |
| 59 | `cinnamon` | Cinnamon | 16 | Neutral | ? | ? |
| 60 | `tomato_paste` | Tomato Paste | 16 | Neutral | ? | ? |
| 61 | `whole_egg` | Whole Egg | 16 | Allergen source | EGG | ? |
| 62 | `e508_potassium_chloride` | Potassium Chloride | 15 | Additive | ? | E508 |
| 63 | `turmeric` | Turmeric | 15 | Neutral | ? | ? |
| 64 | `wheat_bran` | Wheat Bran | 15 | Allergen source | WHEAT | ? |
| 65 | `e450_diphosphates` | Diphosphates | 14 | Additive | ? | E450 |
| 66 | `tapioca_starch` | Tapioca Starch | 14 | Neutral | ? | ? |
| 67 | `cane_sugar` | Cane Sugar | 13 | Neutral | ? | ? |
| 68 | `e202_potassium_sorbate` | Potassium Sorbate | 13 | Additive | ? | E202 |
| 69 | `e306_tocopherol_extract` | Tocopherol-rich Extract | 13 | Additive | ? | E306 |
| 70 | `e965_maltitol` | Maltitol | 13 | Additive | ? | E965 |
| 71 | `peanut` | Peanut | 13 | Allergen source | PEANUT | ? |
| 72 | `vinegar` | Vinegar | 13 | Neutral | ? | ? |
| 73 | `whey_protein_concentrate` | Whey Protein Concentrate | 13 | Allergen source | MILK | ? |
| 74 | `e627_disodium_guanylate` | Disodium Guanylate | 12 | Additive | ? | E627 |
| 75 | `barley` | Barley | 11 | Allergen source | WHEAT | ? |
| 76 | `buttermilk` | Buttermilk | 11 | Allergen source | MILK | ? |
| 77 | `coconut_oil` | Coconut Oil | 11 | Neutral | ? | ? |
| 78 | `e150d_sulfite_ammonia_caramel` | Sulfite Ammonia Caramel | 11 | Additive | SULFITE | E150d |
| 79 | `e321_bht` | BHT | 11 | Additive | ? | E321 |
| 80 | `e420_sorbitol` | Sorbitol | 11 | Additive | ? | E420 |
| 81 | `e472e_datem` | DATEM | 10 | Additive | ? | E472e |
| 82 | `e551_silicon_dioxide` | Silicon Dioxide | 10 | Additive | ? | E551 |
| 83 | `e955_sucralose` | Sucralose | 10 | Additive | ? | E955 |
| 84 | `e250_sodium_nitrite` | Sodium Nitrite | 9 | Additive | ? | E250 |
| 85 | `e200_sorbic_acid` | Sorbic Acid | 8 | Additive | ? | E200 |
| 86 | `e234_nisin` | Nisin | 8 | Additive | ? | E234 |
| 87 | `e304_ascorbyl_palmitate` | Ascorbyl Palmitate | 8 | Additive | ? | E304 |
| 88 | `e414_gum_arabic` | Gum Arabic | 8 | Additive | ? | E414 |
| 89 | `ghee` | Ghee | 8 | Allergen source | MILK | ? |
| 90 | `malt_extract` | Malt Extract | 8 | Allergen source | WHEAT | ? |
| 91 | `cheese` | Cheese | 7 | Allergen source | MILK | ? |
| 92 | `e150c_ammonia_caramel` | Ammonia Caramel | 7 | Additive | ? | E150c |
| 93 | `e160b_annatto` | Annatto | 7 | Additive | ? | E160b |
| 94 | `e171_titanium_dioxide` | Titanium Dioxide | 7 | Additive | ? | E171 |
| 95 | `e301_sodium_ascorbate` | Sodium Ascorbate | 7 | Additive | ? | E301 |
| 96 | `e334_tartaric_acid` | Tartaric Acid | 7 | Additive | ? | E334 |
| 97 | `e951_aspartame` | Aspartame | 7 | Additive | ? | E951 |
| 98 | `hazelnut` | Hazelnut | 7 | Allergen source | TREE_NUT | ? |
| 99 | `sesame_oil` | Sesame Oil | 7 | Allergen source | SESAME | ? |
| 100 | `vanillin` | Vanillin | 7 | Neutral | ? | ? |

## Lower-frequency observed classes requiring a decision (79)

These are not recommended for automatic removal. The marker `allergen source` or a nonempty allergen group indicates the seed?s existing classification; it is not an independent safety assessment.

| Reviewed rows | Model slug | Canonical name | Type | Allergen groups | E-number |
|---:|---|---|---|---|---|
| 6 | `condensed_milk` | Condensed Milk | Allergen source | MILK | ? |
| 6 | `e282_calcium_propionate` | Calcium Propionate | Additive | ? | E282 |
| 6 | `e332_potassium_citrate` | Potassium Citrate | Additive | ? | E332 |
| 6 | `e412_guar_gum` | Guar Gum | Additive | ? | E412 |
| 6 | `e451_triphosphates` | Triphosphates | Additive | ? | E451 |
| 6 | `e466_carboxymethyl_cellulose` | Carboxymethyl Cellulose | Additive | ? | E466 |
| 6 | `e491_sorbitan_monostearate` | Sorbitan Monostearate | Additive | ? | E491 |
| 6 | `e903_carnauba_wax` | Carnauba Wax | Additive | ? | E903 |
| 6 | `lactose` | Lactose | Allergen source | MILK | ? |
| 6 | `potato_starch` | Potato Starch | Neutral | ? | ? |
| 5 | `butter_oil` | Butter Oil | Allergen source | MILK | ? |
| 5 | `cardamom` | Cardamom | Neutral | ? | ? |
| 5 | `e110_sunset_yellow` | Sunset Yellow FCF | Additive | ? | E110 |
| 5 | `e1520_propylene_glycol` | Propylene Glycol | Additive | ? | E1520 |
| 5 | `e222_sodium_hydrogen_sulfite` | Sodium Hydrogen Sulfite | Additive | SULFITE | E222 |
| 5 | `e407_carrageenan` | Carrageenan | Additive | ? | E407 |
| 5 | `e452_polyphosphates` | Polyphosphates | Additive | ? | E452 |
| 5 | `e461_methyl_cellulose` | Methyl Cellulose | Additive | ? | E461 |
| 5 | `e904_shellac` | Shellac | Additive | ? | E904 |
| 5 | `walnut` | Walnut | Allergen source | TREE_NUT | ? |
| 5 | `wheat_starch` | Wheat Starch | Allergen source | WHEAT | ? |
| 4 | `e160a_beta_carotene` | Beta-carotene | Additive | ? | E160a |
| 4 | `e310_propyl_gallate` | Propyl Gallate | Additive | ? | E310 |
| 4 | `e401_sodium_alginate` | Sodium Alginate | Additive | ? | E401 |
| 4 | `e475_polyglycerol_esters` | Polyglycerol Esters of Fatty Acids | Additive | ? | E475 |
| 4 | `e501_potassium_carbonates` | Potassium Carbonates | Additive | ? | E501 |
| 4 | `e950_acesulfame_k` | Acesulfame K | Additive | ? | E950 |
| 4 | `milk_powder` | Milk Powder | Allergen source | MILK | ? |
| 4 | `semolina` | Semolina | Allergen source | WHEAT | ? |
| 4 | `soy_protein_concentrate` | Soy Protein Concentrate | Allergen source | SOY | ? |
| 4 | `soy_sauce` | Soy Sauce | Allergen source | SOY | ? |
| 4 | `wheat_germ` | Wheat Germ | Allergen source | WHEAT | ? |
| 4 | `whole_milk_powder` | Whole Milk Powder | Allergen source | MILK | ? |
| 3 | `all_purpose_flour` | All-Purpose Flour | Allergen source | WHEAT | ? |
| 3 | `e123_amaranth` | Amaranth | Additive | ? | E123 |
| 3 | `e129_allura_red` | Allura Red AC | Additive | ? | E129 |
| 3 | `e133_brilliant_blue` | Brilliant Blue FCF | Additive | ? | E133 |
| 3 | `e163_anthocyanins` | Anthocyanins | Additive | ? | E163 |
| 3 | `e251_sodium_nitrate` | Sodium Nitrate | Additive | ? | E251 |
| 3 | `e319_tbhq` | TBHQ | Additive | ? | E319 |
| 3 | `e338_phosphoric_acid` | Phosphoric Acid | Additive | ? | E338 |
| 3 | `e421_mannitol` | Mannitol | Additive | ? | E421 |
| 3 | `e481_sodium_stearoyl_lactylate` | Sodium Stearoyl Lactylate | Additive | MILK | E481 |
| 3 | `e635_disodium_5_ribonucleotides` | Disodium 5-ribonucleotides | Additive | ? | E635 |
| 3 | `e960_steviol_glycosides` | Steviol Glycosides | Additive | ? | E960 |
| 3 | `e967_xylitol` | Xylitol | Additive | ? | E967 |
| 3 | `egg_powder` | Egg Powder | Allergen source | EGG | ? |
| 3 | `egg_yolk` | Egg Yolk | Allergen source | EGG | ? |
| 3 | `high_fructose_corn_syrup` | High Fructose Corn Syrup | Neutral | ? | ? |
| 3 | `malt` | Malt | Allergen source | WHEAT | ? |
| 3 | `parmesan_cheese` | Parmesan Cheese | Allergen source | MILK | ? |
| 3 | `peanut_butter` | Peanut Butter | Allergen source | PEANUT | ? |
| 3 | `peanut_oil` | Peanut Oil | Allergen source | PEANUT | ? |
| 3 | `rye` | Rye | Allergen source | WHEAT | ? |
| 3 | `salmon` | Salmon | Allergen source | FISH | ? |
| 3 | `shrimp` | Shrimp | Allergen source | SHELLFISH | ? |
| 3 | `sour_cream` | Sour Cream | Allergen source | MILK | ? |
| 3 | `squid` | Squid | Allergen source | SHELLFISH | ? |
| 3 | `textured_vegetable_protein` | Textured Vegetable Protein | Allergen source | SOY | ? |
| 3 | `whey_protein_isolate` | Whey Protein Isolate | Allergen source | MILK | ? |
| 2 | `e122_carmoisine` | Carmoisine | Additive | ? | E122 |
| 2 | `e281_sodium_propionate` | Sodium Propionate | Additive | ? | E281 |
| 2 | `mozzarella_cheese` | Mozzarella Cheese | Allergen source | MILK | ? |
| 2 | `soy_flour` | Soy Flour | Allergen source | SOY | ? |
| 1 | `almond_flour` | Almond Flour | Allergen source | TREE_NUT | ? |
| 1 | `e100_curcumin` | Curcumin | Additive | ? | E100 |
| 1 | `e124_ponceau_4r` | Ponceau 4R | Additive | ? | E124 |
| 1 | `e132_indigotine` | Indigotine | Additive | ? | E132 |
| 1 | `e151_brilliant_black` | Brilliant Black BN | Additive | ? | E151 |
| 1 | `e224_potassium_metabisulfite` | Potassium Metabisulfite | Additive | SULFITE | E224 |
| 1 | `e262_sodium_acetate` | Sodium Acetate | Additive | ? | E262 |
| 1 | `e410_locust_bean_gum` | Locust Bean Gum | Additive | ? | E410 |
| 1 | `e417_tara_gum` | Tara Gum | Additive | ? | E417 |
| 1 | `e460_cellulose` | Cellulose | Additive | ? | E460 |
| 1 | `e504_magnesium_carbonates` | Magnesium Carbonates | Additive | ? | E504 |
| 1 | `e509_calcium_chloride` | Calcium Chloride | Additive | ? | E509 |
| 1 | `mackerel` | Mackerel | Allergen source | FISH | ? |
| 1 | `sesame_seed` | Sesame Seed | Allergen source | SESAME | ? |
| 1 | `sodium_caseinate` | Sodium Caseinate | Allergen source | MILK | ? |

## Training limitation and approval steps

- The reviewed dataset has 179 distinct labels overall, but the current train split has examples for only 164 classes. Fifteen observed classes have no training rows after source-group splitting; they cannot be learned by this baseline until more reviewed examples are added or split assignments are revisited without leakage.
- For the approval page, first resolve the label-field contract. If Deemantha approves a hard 100, decide on the shortlist plus any essential substitutions, and mark every seeded row Include or Exclude.
- Record the reviewer, date, and reason for exclusions. Keep excluded labels in the annotation archive and backend dictionary unless Deemantha separately approves deletion.
- Agree on the required augmentation count per included class. The existing 3,000 variants cover 157 of 164 train classes, with per-class counts from 1 to 234; they do not meet a fixed N-per-class criterion.
- Export from `taxonomy_freeze_approval.html` only after actual review. The HTML export is a decision record and does not itself modify `entities.csv` or retrain the model.
