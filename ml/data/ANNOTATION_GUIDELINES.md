# FoodLence OCR Annotation Guidelines

## Frozen entity contract

`ml/data/entities.csv` is the annotation vocabulary for this sprint. For rows with `in_db_seed=true`, `slug` must exactly equal `kb.ingredients.slug` from the seed SQL. Use that exact value as `label`; never use a display name, FL ID, E-number, or guessed synonym as the label.

Rows with `in_db_seed=false` use a `PROPOSED::` prefix and are proposals only. Do not use them as active labels until Deemantha approves the entity and adds it to the seed. The aligned crosswalk leaves `database_slug` blank for unresolved classes and records the proposal and reason.

Seed canonical names, ingredient types, curated aliases, additive E-number/category/concern metadata, and allergen code/certainty mappings are copied from the SQL seed files. `allergen_groups` lists seed codes; `allergen_certainty` preserves each code's certainty. These mappings do not establish that a particular product contains an allergen or is safe.

## Reviewing and segmenting OCR

1. Open the image in `image_path` and compare it with the untouched `raw_ocr_text`. Do not replace the source OCR value.
2. Use `segment()` in `ml/inference.py` as the starting point. It starts after an `Ingredients:` heading when present, stops at recognized nutrition/storage/manufacturer headings, converts line breaks to separators, and splits on commas, semicolons, and parentheses. It does not decide whether a phrase is an ingredient, parse percentages, or distinguish precautionary statements.
3. Check the segments against the image. Drop quantities and standalone percentages such as `55%` from labels, while preserving the ingredient phrase. Parentheses can contain a compound ingredient or sub-ingredients; annotate explicit listed components separately when they are visible. Do not infer undisclosed components.
4. `Contains:` is an explicit presence declaration and uses `is_precautionary=false`. `May contain`, `may contain traces of`, `traces of`, and facility-handling statements are precautionary and use `is_precautionary=true`. Keep these separate from the main ingredient list. `segment()` does not apply this distinction; the annotator must.

## Annotation fields

- `sample_id`: stable link to the OCR capture; use the agreed identifier for its `image_path` consistently.
- `source_id`: common product/package group ID for multiple captures of the same product. Do not invent relationships; leave blank pending identification if unknown.
- `text`: exact OCR phrase for one ingredient/additive mention, including OCR noise. This is the model input.
- `label`: exact approved `kb.ingredients.slug`; leave blank while unresolved.
- `fl_class_id`: fill only when the aligned crosswalk has an approved mapping; this is not the model label.
- `entity_type`: `ingredient`, `additive`, or `unknown` when classification is not possible.
- `is_precautionary`: true only for explicit precautionary wording; a `Contains:` declaration is not precautionary.
- `annotation_status`: `reviewed` only after a human checks image, text, and slug; `ambiguous` for uncertain OCR/mapping or a missing class; `rejected` for non-ingredient text or false OCR detections. Automated matching never constitutes human review.
- `notes`: concise transcription correction, context, uncertainty, or follow-up. Keep the raw OCR in the source file.
- `rationale`: explain visible-text and exact canonical/curated-alias/crosswalk evidence. Do not write a rationale for a guessed mapping.

## Edge cases

- **E-numbers and INS codes:** map only through an exact seed `e_number`; accept E### and INS ### spelling/spacing variants for the same code. Retain the observed OCR form in `text` and use the approved additive slug in `label`. If printed number and name disagree, mark `ambiguous` and record both.
- **Compound ingredients:** annotate the visible phrase and explicit named sub-ingredients. Never map a mixture to a chemically related but distinct entity.
- **OCR typos:** retain the noisy phrase in `text`; note a visually confirmed reading. Label only when the image makes the entity clear; otherwise mark `ambiguous`.
- **Local aliases:** use only aliases explicitly present in the seed. Seed examples include `Maida` and `Atta` for wheat flour, `Til` for sesame seed, `Dahi` for curd, `Kaju` for cashew, and `Pol Kiri` for coconut milk. Confirm context; do not invent translations.
- **Unknown or missing phrases:** use `entity_type=unknown`, blank `label`/`fl_class_id`, and `annotation_status=ambiguous` if it may be a real entity but has no approved mapping. Recommend a seed addition in notes. Never use `PROPOSED::` as a training label. Use `rejected` for text that is not an ingredient/additive.
- **Allergen statements:** annotate explicit `Contains:` presence separately from `May contain` precautionary text. Missing allergen text does not mean allergen-free, and seed mappings do not prove a product contains a particular allergen.

## Review discipline

Work from the image, one mention per annotation row. Keep automatic suggestions separate from reviewed labels. Use the actual reviewer's identity and a concise rationale. Reuse one `source_id` for images of the same package so future splits can keep them together.
