# Hybrid error analysis

- Reviewed input rows: 546; one-segment evaluated rows: 532; multi/no-segment excluded: 14
- Case counts: `{"correct": 394, "correct_low_confidence": 54, "multi_segment_excluded": 14, "unmatched": 76, "wrong_prediction": 8}`
- Wrong/unmatched match methods: `{"fuzzy": 3, "model": 5, "unmatched": 76}`

## Lowest-recall classes

Priority ordering is descriptive (lowest recall first), not a claim that a class is inherently difficult. Review the phrases and gold labels before changing the taxonomy or matcher.

- `e476_pgpr`: recall 0.000, support 4, errors 4
- `e306_tocopherol_extract`: recall 0.000, support 3, errors 3
- `wheat_grain`: recall 0.000, support 3, errors 3
- `buttermilk`: recall 0.000, support 2, errors 2
- `e307_alpha_tocopherol`: recall 0.000, support 2, errors 2
- `e450_diphosphates`: recall 0.000, support 2, errors 2
- `e491_sorbitan_monostearate`: recall 0.000, support 2, errors 2
- `whole_egg`: recall 0.000, support 2, errors 2
- `butter_oil`: recall 0.000, support 1, errors 1
- `condensed_milk`: recall 0.000, support 1, errors 1
- `e122_carmoisine`: recall 0.000, support 1, errors 1
- `e150c_ammonia_caramel`: recall 0.000, support 1, errors 1
- `e150d_sulfite_ammonia_caramel`: recall 0.000, support 1, errors 1
- `e151_brilliant_black`: recall 0.000, support 1, errors 1
- `e1520_propylene_glycol`: recall 0.000, support 1, errors 1
- `e171_titanium_dioxide`: recall 0.000, support 1, errors 1
- `e234_nisin`: recall 0.000, support 1, errors 1
- `e281_sodium_propionate`: recall 0.000, support 1, errors 1
- `e282_calcium_propionate`: recall 0.000, support 1, errors 1
- `e304_ascorbyl_palmitate`: recall 0.000, support 1, errors 1
- `e332_potassium_citrate`: recall 0.000, support 1, errors 1
- `e334_tartaric_acid`: recall 0.000, support 1, errors 1
- `e451_triphosphates`: recall 0.000, support 1, errors 1
- `e466_carboxymethyl_cellulose`: recall 0.000, support 1, errors 1
- `e472e_datem`: recall 0.000, support 1, errors 1

## Most frequent unmatched or incorrect phrases

- `471` (gold `e471_mono_and_diglycerides` → predicted `__UNMATCHED__`; method `unmatched`): 3
- `476` (gold `e476_pgpr` → predicted `__UNMATCHED__`; method `unmatched`): 3
- `INS 320` (gold `e320_bha` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `INS322` (gold `e322_lecithin` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `PRESERVED WITH MIXED TOCOPHEROLS` (gold `e306_tocopherol_extract` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `VITAMIN E SUPPLEMENT` (gold `e307_alpha_tocopherol` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `CHOCOLATE LIQUOR` (gold `cocoa_mass` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `Eggs` (gold `whole_egg` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `Wheat` (gold `wheat_grain` → predicted `wheat_flour`; method `model`): 2
- `331` (gold `e331_sodium_citrate` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `CULTURED MILK` (gold `buttermilk` → predicted `cow_milk`; method `model`): 2
- `FROM SOYABEAN` (gold `soybean` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `LIQUID GLUCOSE` (gold `glucose_syrup` → predicted `__UNMATCHED__`; method `unmatched`): 2
- `VEGETABLE GLYCERIN` (gold `e422_glycerol` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `VEGETABLE. GLYCERIN` (gold `e422_glycerol` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `501` (gold `e501_potassium_carbonates` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `508` (gold `e508_potassium_chloride` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `504` (gold `e504_magnesium_carbonates` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `151` (gold `e151_brilliant_black` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `Pecin` (gold `e440_pectin` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `509` (gold `e509_calcium_chloride` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `INS 903` (gold `e903_carnauba_wax` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `INS 171` (gold `e171_titanium_dioxide` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `INS 122` (gold `e122_carmoisine` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `475` (gold `e475_polyglycerol_esters` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `491` (gold `e491_sorbitan_monostearate` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `1520` (gold `e1520_propylene_glycol` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `422` (gold `e422_glycerol` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `202` (gold `e202_potassium_sorbate` → predicted `__UNMATCHED__`; method `unmatched`): 1
- `281` (gold `e281_sodium_propionate` → predicted `__UNMATCHED__`; method `unmatched`): 1

## Limitations

- These cases come from the previously reused internal test split, which has normalized phrase overlap across source groups.
- Multi-segment phrases are listed in the error CSV but excluded from per-class metrics because their single gold label cannot be compared unambiguously to several analyzer outputs.
- Do not add aliases or change labels solely to improve these results; verify candidate identity and evidence first.

See `hybrid_error_cases.csv` for individual rows and `hybrid_low_recall_classes.csv` for every evaluated class.
