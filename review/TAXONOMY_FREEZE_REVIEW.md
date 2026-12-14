# Taxonomy freeze review package

**Status: pending Deemantha review.** This file is a decision aid, not an approved taxonomy. Do not remove classes or change labels until the backend and ML owners confirm the target class set.

## Contract finding

The current backend schema defines `kb.ingredients.slug` and `kb.ingredients.canonical_name`; it does not define `Ingredients.standard_name`. The DB schema comment and `app/db/README.md` specify `kb.ingredients.slug` as the model label contract. Please confirm whether the responsibility's `standard_name` means `canonical_name`, or whether another runtime schema is intended. Training labels currently match seeded slugs exactly; names are display/canonical names, not model labels.

## Inventory

- Seed-authoritative entities in `entities.csv`: **323**.
- Proposal-only rows: **101**; none are active labels.
- Distinct labels in reviewed annotations: **179**, all of which were checked to match seeded slugs.
- Reviewed labeled annotations: **3471**.
- Seed entities observed in reviewed labels: **179**.
- Frequency-ranked discussion shortlist: **100** (top 100 observed seeded labels).

`taxonomy_freeze_review.csv` includes every seed entity and proposal, reviewed-row frequency, and blank reviewer decision/sign-off columns. `top_100_frequency_shortlist=true` is a frequency-based discussion aid only; it is not a scientific, allergen-priority, or final inclusion decision. It can omit rare but important allergen sources or additives, so review those deliberately.

## Decisions needed from Deemantha

1. Confirm the deployed label field and exact contract (`slug` per current schema, or another field/schema).
2. Select and approve approximately 100 classes, including any low-frequency allergen/additive classes that must be retained.
3. Confirm each selected slug and canonical name against the authoritative seed.
4. Record reviewer decision, name, date, and notes in the CSV; leave proposals inactive until added to the seed.
5. Define the target N for augmentation per approved class. Current generated augmentation is 3,000 total variants across 157 of 164 train classes, with 7 train classes receiving none; that does not satisfy a fixed per-class N.

No sign-off has been recorded, and this package does not change `entities.csv`, annotation labels, splits, or model outputs.
