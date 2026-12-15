# Leakage-safe split feasibility audit

**Date:** 16 December 2026  
**Input:** `ml/data/annotated/ocr_ingredients.csv`  
**Existing split report:** `ml/data/splits/split_report.json`

## Findings

- There are **3,471 reviewed labeled rows** covering **179 labels**. The current model taxonomy covers 116 of those labels.
- The existing test contains 546 reviewed rows that are also present in the annotation master. Excluding their sample IDs leaves 2,925 rows for development.
- Existing source/sample IDs do not cross splits, but normalized text does: 227 unique phrases overlap train/validation, 231 train/test, and 175 validation/test.
- Treating both source IDs and normalized text as indivisible groups creates 15 connected components across all reviewed rows. The largest contains 3,448 rows. Excluding existing test sample IDs leaves 13 components, with one component of 2,904 rows. This cannot produce useful 70/15/15 splits.
- A diagnostic that kept each normalized phrase only in the highest-priority existing split (train, then validation, then test) would leave 2,378 train, 61 validation, and 54 test rows, with zero phrase overlap. Those evaluation sets are too small and imbalanced for the intended evaluation.

## Decision

No replacement split files were generated. Strictly grouping by both `source_id` and normalized phrase is infeasible on this corpus because frequent phrases connect almost every product group. Removing duplicate phrases from evaluation would discard most validation and test rows.

Removing Roboflow suffixes such as `_jpg.rf.<hash>` reveals 71 of 88 test base names and 68 of 87 validation base names also in training. These are potential related images. The existing split measures internal performance only. Product independence remains unverified.

The current test set has already been used repeatedly, so it should not be presented as a pristine final benchmark. A stronger final evaluation requires additional independently collected and reviewed product groups with enough phrase diversity. Keep source/product groups together when splitting; report phrase overlap separately until a sufficiently large phrase-disjoint corpus exists.

No source data or existing split files were modified. Machine-readable details are in `leakage_split_feasibility.json`.
