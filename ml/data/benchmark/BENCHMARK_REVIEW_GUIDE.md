# FoodLence benchmark review guide

## Quick option for assisted review

Open the [assisted review page](../annotated/benchmark_review/assisted_review/review.html) in your browser. From the backend PowerShell terminal you can run

```powershell
Start-Process ".\ml\data\annotated\benchmark_review\assisted_review\review.html"
```

Click a phrase under the image to fill the form. Expand **Second OCR pass** to compare readings. Check the printed phrase, product identity and declaration before recording a decision. Click **Save mention** before selecting another phrase. Export before closing. Suggestions remain pending until you make a decision. Keep the separate blind review page below for reviewers who should not see suggested labels.

Review the 85 packaging images in your browser. Save one record for each ingredient or additive you can identify. Keep uncertain cases visible so they can be checked later.

## 01 · Open the review page

In VS Code, open a PowerShell terminal in the FoodLence-Backend folder and run

```powershell
Start-Process ".\ml\data\annotated\benchmark_review\review.html"
```

The [generated review page](../annotated/benchmark_review/review.html) should show **1 / 85**, a package image, OCR text and a form. The file named `ml/data/benchmark/benchmark_review.html` is the template. It has no image records when opened directly.

If the image is missing, open the generated file directly in Chrome or Edge and check that the original JPGs are still in the Downloads folder named `Image Dataset of Ingredients (1).pdf`. A teammate needs access to the original images too.

## 02 · Check the product

Click the image to enlarge it. Compare it with the OCR text. Look for a barcode, product name and variety, or an identifier in the original collection records. Check whether the same product appeared in the earlier [OCR collection](raw/ocr_samples.csv) or elsewhere in this batch.

| Field | What to enter |
|---|---|
| Reviewer | Your own name or agreed reviewer ID. |
| Product identifier | Use a real identifier from the package or collection records. Leave it blank if unknown. The image number alone cannot establish product identity. |
| Product check | Choose `confirmed_new` only when you have evidence that the product is new to the benchmark and absent from earlier data. Use `pending` if unsure, `duplicate` for a confirmed repeat, or `unusable` if the capture cannot be evaluated. |
| Origin relative to local market | Choose `local` or `imported` only with evidence. Otherwise use `unknown`. Language alone is insufficient. |

**Start with these images.** The screening flags are clues. An empty duplicate list does not establish independence.

| Image | What to check |
|---|---|
| 01 | OCR is mostly garbled. Record the problem and move on if you cannot select a useful phrase. |
| 02 and 03 | Compare both packages before deciding whether they show the same product. |
| 08 and 09 | Check for another possible repeat. |
| 17 | Compare with prior images whose names start with `in48_` in the OCR collection. |
| 48 | OCR is blank. Record the missing text rather than typing a replacement. |

## 03 · Save each phrase

1. Highlight one phrase in the OCR text. Check that **Observed OCR phrase** contains your selection exactly, including spelling mistakes and capitalization. If needed, copy and paste it manually.
2. Compare the phrase with the printed label. Select the exact **Database slug** from the dropdown. Search [entities.csv](entities.csv) by canonical name or alias if necessary. Leave the slug blank for an unresolved mapping.
3. Set **Declaration** to `ingredient_or_contains` for a listed ingredient or a “Contains” statement. Use `precautionary` for “May contain”, “Traces of” or shared facility warnings. Keep `unspecified` when unclear.
4. Choose **Decision** using the table below. Write **Rationale and product evidence** in your own words. Include what the package shows, why the slug fits and how you checked the product.
5. Click **Save mention**. Check that the record appears below the button and the saved count increases. Repeat for every mention before clicking **Next**. Unsaved fields are cleared when you navigate.

| Decision | When to use it |
|---|---|
| `pending_review` | You still need evidence, including confirmation of product identity. |
| `reviewed` | You checked the image, OCR phrase and slug yourself, confirmed a new product, entered its identifier and selected a declaration. |
| `ambiguous` | The phrase is unclear, several labels fit, or the vocabulary lacks a suitable label. Explain the uncertainty. |
| `rejected` | The selection is noise or unrelated text. For a blank or unusable capture, leave phrase and slug empty, record the reason and save the exclusion. |

Leave out standalone percentages, quantities, nutrition facts and storage instructions. For a compound ingredient, record each explicitly listed component separately. Keep declarations separate even when the same ingredient appears twice. See the [annotation guidelines](ANNOTATION_GUIDELINES.md) for more examples.

## 04 · Worked example for image 02

Click **Next** from image 01. The OCR text includes `Peanuts (95%)`. Select just `Peanuts`. The following example assumes the printed phrase is clear but you have not yet resolved the possible duplicate with image 03.

| Field | Example entry |
|---|---|
| Reviewer | Enter your own name |
| Product identifier | Leave blank until identified |
| Product check | `pending` |
| Origin | `unknown` |
| Observed OCR phrase | `Peanuts` |
| Database slug | `peanut` if the image confirms it |
| Declaration | `ingredient_or_contains` |
| Decision | `pending_review` |
| Rationale and product evidence | The OCR lists Peanuts at 95%. Product identity still needs comparison with image 03. |

Click **Save mention**. Continue with the next ingredient. If you later resolve a pending record, use **Remove** on that record and save the corrected entry once. Check the other records for that product too.

## 05 · Export and hand over

1. Click **Export draft CSV** after each session and before closing the browser. The browser may remember saved entries locally. The export is your portable copy.
2. Look in Downloads for `benchmark_review_draft.csv`. Check the latest download if your browser adds a number. The count represents saved mentions and exclusions, so it can differ from 85.
3. Keep the CSV intact and share it in this chat for validation. You do not need to replace any training or test CSV.

The export is a draft. Before scoring, check product overlap, repeated records, label validity and missing OCR. Only confirmed independent, reviewed examples qualify for the benchmark. Keep exclusions in the report.
