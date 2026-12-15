# Independent benchmark preparation

## Automated screening results

Two Tesseract passes using different page layouts covered 85 images. The first pass produced 1,017 candidate segments in 776 phrase, declaration and suggested label groups. These include OCR noise and headings. Five images require duplicate checks, counting both members of each flagged pair within this batch.

| Screening result | Segments |
|---|---:|
| Exact seed suggestion with matching OCR phrase and declaration in both passes | 48 |
| Exact seed suggestion in the first pass only | 14 |
| No exact seed suggestion | 948 |
| Could not align parsed phrase to original OCR | 7 |

The 62 suggestions span 21 slugs and 31 images. Matching uses seeded names, aliases and explicit E codes with case and spacing normalization and optional trailing percentages. Both passes use the same OCR engine. Agreement cannot establish accuracy. The seed vocabulary also informs backend matching, so using these suggestions as reference labels would bias evaluation.

No independent product identities or human labels have been confirmed by this procedure. Independent macro-F1 and local versus imported performance remain unmeasured. The [assisted review instructions](../data/benchmark/BENCHMARK_REVIEW_GUIDE.md) explain how to finish individual records. The script `ml/data/benchmark/auto_review_benchmark.py` stores draft CSVs, the review page and summary under `ml/data/annotated/benchmark_review/assisted_review/`.

The local pilot contains 85 packaging images. Tesseract produced nonempty text for 84. Image 01 has garbled OCR and 48 has none. No products have confirmed independence or human reference labels yet.

Open `ml/data/annotated/benchmark_review/review.html` locally on the machine with the original images. The page uses local file links and the seeded slugs in `entities.csv`. Save each mention, then export the draft CSV before closing.

## Review priorities

| Images | Reason to check |
|---|---|
| 17 and previous in48 captures | Similar OCR across collections. Check whether the same product appeared before. |
| 02 and 03, 08 and 09 | Similar OCR within the pilot. Check each pair for duplicate products. |
| 01 and 48 | Record unreadable OCR separately so missing text stays visible in coverage reporting. |

The screen compared each image to all 760 prior captures and earlier pilot images. It flags equal SHA-256 hashes or base names, image difference hashes within 32 of 256 bits, or at least four shared word trigrams covering half of the smaller set. These heuristic thresholds can miss related products and flag unrelated ones.

Confirm product identity from packaging or collection records before marking a product new. Keep uncertain products pending. Record local or imported origin only with evidence. Follow the [annotation guidelines](../data/ANNOTATION_GUIDELINES.md) and preserve observed OCR spelling. Check all mentions, including unknowns. Keep duplicates and previously seen products out of the independent evaluation. Freeze the reviewed benchmark before comparing models. Report missing OCR, ambiguous mentions and review exclusions separately.

## Reproduce with a fresh output folder

From the repository root, run the following with Python, Pillow and Tesseract installed.

```powershell
python ml/data/benchmark/prepare_benchmark.py "C:\path\to\label-images" --output ml/data/annotated/benchmark_new
```

The script reads the original image paths from the raw capture CSV. It writes the local review page, captures.csv and screening.json. Review decisions stay in the browser until exported. The original benchmark pilot folder was superseded by benchmark_review after retrying empty OCR with sparse text detection.
