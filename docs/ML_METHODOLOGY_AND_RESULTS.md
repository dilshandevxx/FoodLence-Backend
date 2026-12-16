# FoodLence ingredient recognition

**Sprint 3 report · Rashmika · 16 December 2026 · v0.4.0**

The ingredient classifier achieved **0.9801 macro-F1** on 482 internal OCR phrases. The hybrid backend achieved **0.8678 macro-F1** on 532 single-segment inputs. Both exceeded the internal target of 0.85. Repeated phrases and reuse of the test set limit what these scores tell us about new products.

## 1. Research objective and scope

FoodLence needs to connect imperfect package text to ingredient records. For example, OCR may produce `wheatt flour`. The model proposes `wheat_flour`, the key that the backend uses to retrieve ingredient information. The knowledge base supplies allergen and additive relationships. The backend applies the selected profile and distinguishes a direct ingredient declaration from a precautionary warning.

The learning task is single-label classification of one phrase at a time. A package can produce many phrases. One ingredient can also link to several allergens. The reported F1 scores measure ingredient identification. They cannot establish whether the application correctly assesses every product for a particular person.

## 2. From packaging images to examples

Tesseract extracted OCR text from ingredient regions of packaging images. The local collection contains 760 captures. The [pre-annotation script](../ml/data/preannotate_ocr.py) segments the text, retains observed wording and suggests database labels. The phrase review workflow groups repeated text so a decision can be applied to multiple mentions. The [annotation guidelines](../ml/data/ANNOTATION_GUIDELINES.md) define how to record uncertain text and precautionary declarations.

The annotation CSV contains 6,611 mentions. The split script retained 3,471 records marked `reviewed` with a label. It excluded 1,887 ambiguous and 1,253 rejected records. These are stored workflow statuses. This evaluation did not independently establish that a person checked each label against the package. A propagated error can affect several mentions.

The [approved taxonomy](../review/taxonomy_freeze_approval.json) defines 116 output labels using `kb.ingredients.slug`. The [entity vocabulary](../ml/data/entities.csv) also contains entries outside that model scope. Filtering to the approved labels explains the difference between the split sizes and the classifier evaluation counts.

| Partition | All eligible mentions | Within the 116 classes | Outside the 116 classes |
|---|---:|---:|---:|
| Training | 2,378 | 2,153 | 225 |
| Validation | 547 | 485 | 62 |
| Internal test | 546 | 482 | 64 |

The [split script](../ml/data/create_splits.py) targeted 70/15/15 with seed 5104. It kept source IDs together. The split audit found zero shared sample IDs and zero shared source IDs between partitions. It also found 227 distinct normalized texts shared by training and validation, 231 by training and test, and 175 by validation and test. Different source IDs can represent the same product.

Earlier experiments generated 3,000 training-only noisy variants. The v0.4.0 run used **zero synthetic rows**. Its trainer reserved 432 of the 2,153 eligible training rows for calibration and fit the classifier on 1,721. It grouped related filenames and kept at least one fitting example per class. This grouping applies within the training partition.

## 3. Model selection

The [comparison experiment](../ml/evaluation/compare_approved_models.py) used five-fold GroupKFold by source ID and GridSearchCV with macro-F1. Equal weighting across classes makes poor performance on less common classes more visible. The table comes from the [comparison CSV](../ml/reports/approved_model_comparison.csv) and precedes final calibration.

| Classifier | Selected setting | Mean CV macro-F1 | Validation macro-F1 | Validation weighted-F1 | Allergen-class recall |
|---|---|---:|---:|---:|---:|
| LinearSVC | C = 1 | 0.9161 | 0.9371 | 0.9804 | 0.9200 |
| Logistic regression | C = 2 | 0.8294 | 0.7971 | 0.9320 | 0.6767 |
| Complement NB | alpha = 0.1 | 0.8148 | 0.8061 | 0.9026 | 0.7290 |

LinearSVC led on all four measures. Its TF-IDF vectorizer extracts character sequences of length three to five inside padded word boundaries. The strings “wheat” and “wheatt” share sequences such as “whe” and “heat”. Those shared features help with small OCR errors. Sublinear term frequency reduces the influence of repetition. Balanced class weights give less frequent classes greater influence during fitting.

## 4. Confidence and backend decisions

LinearSVC produces a score for each class. The [temperature classifier](../ml/temperature.py) chooses one positive temperature T by minimizing negative log likelihood on the calibration rows. For scores s, it computes `softmax(s / T)`. Division by the same positive number preserves the winning class. It changes the confidence and can change whether the backend accepts the prediction.

The fitted temperature was **0.17454**. Only 63 classes occurred in calibration. The other 53 share the same adjustment without direct calibration examples. Validation log loss decreased from 2.9703 to 0.0902 compared with applying softmax directly to the original scores. Lower log loss means the model assigned more probability to the correct answers overall. Individual classes can still be poorly calibrated.

The [backend analyzer](../app/knowledge_base/allergen_engine.py) follows the [model contract](../ml/MODEL_CONTRACT.md).

1. Segment OCR text and retain precautionary context.
2. Give exact and alias database matches priority.
3. Accept an ML candidate when its confidence reaches the configured threshold and the slug resolves in the database.
4. Route uncertain or unresolved cases to database matching. Preserve unmatched cases when no match succeeds. The database path also works with ML disabled.
5. Look up ingredient relationships and apply profile rules to produce findings.

Version 0.4.0 retained the **0.90** threshold. Of 485 in-scope validation rows, 453 cleared it and 452 of those were correct. Eight of 62 outside-scope validation rows also cleared it. On the test split, six of 64 outside-scope rows cleared it. These counts precede database precedence. They motivate further testing of unknown ingredients and threshold selection.

## 5. Internal results

| Measure | Classifier alone | Hybrid backend |
|---|---:|---:|
| Rows scored | 482 | 532 |
| Represented labels | 110 | 156 |
| Macro precision | 0.9780 | 0.8711 |
| Macro recall | 0.9877 | 0.8686 |
| Macro-F1 | 0.9801 | 0.8678 |
| Weighted-F1 | 0.9909 | 0.9499 |
| Accuracy | 0.9917 | 0.9436 |
| Allergen-class recall | 0.9799 | 0.9762 |

The [classifier evaluation](../ml/models/v0_4_0/final_evaluation_report.json) takes the highest-scoring class without rejection on in-scope phrases. Six approved labels had no test examples. The [hybrid evaluation](../ml/reports/v0_4_0/hybrid_pipeline_evaluation.md) processed 546 inputs and excluded 14 multi-segment rows because each source row had only one reference label. It counted 249 exact, 31 alias, 197 model, 28 fuzzy and 27 unmatched results. The difference between the two scores cannot isolate the effect of adding database matching.

F1 is the harmonic mean of precision and recall for a class. Macro-F1 averages the individual F1 scores over represented reference classes. Weighted-F1 gives more weight to classes with more examples. Allergen-class recall averages correct ingredient identification across 51 allergen-related classes in the model evaluation and 54 in the hybrid evaluation. It does not measure the fraction of all dangerous packages detected.

### Error analysis

| Reference label | Predicted label | Count | Follow-up |
|---|---|---:|---|
| Buttermilk | Textured vegetable protein | 2 | Check the original OCR, reference annotations and database fallback for dairy terms. |
| Sodium citrate | Sodium nitrate | 1 | Test similar chemical names alongside explicit additive codes. |
| Wheat flour | Wheat grain | 1 | Test whether processing qualifiers survive segmentation and OCR. |

The four errors were reproduced by loading the saved model and scoring the 482 phrases. Review the [confusion matrix](../ml/models/v0_4_0/confusion_matrix.png) with its [class index](../ml/models/v0_4_0/confusion_matrix_class_index.csv). The model-only errors do not establish which warnings the full backend would issue.

The recorded warm CPU benchmark for a single `predict()` call had a median of 1.01 ms and p95 of 2.42 ms over 482 calls. This met the 50 ms classifier target. The measurement excludes model loading, OCR, database queries, network time and mobile rendering.

## 6. Interpretation and remaining work

The [training diagnostics](../ml/models/v0_4_0/diagnostics.json) show that 433 of 482 in-scope test rows repeat normalized training text. A separate check restricted to 66 in-scope rows from filename families absent in training and validation produced macro-F1 of 0.9444. Filename novelty and phrase novelty are different checks. Neither establishes product independence. Reusing the internal test split during development also limits generalization claims.

The [benchmark screening](../ml/reports/benchmark_screening.md) covered 85 additional images. Independent F1 and local versus imported performance remain unmeasured. Verify product identities, remove duplicates, establish origin from evidence and check reference labels before scoring. Report missing OCR and ambiguous cases alongside the scored subset.

The [retraining check](../ml/reports/retraining_verification.md) verified read-only extraction and isolated candidate export. All 34 live mentions were pending. A test fixture exercised the training path. Real corrections still require review. Evaluate any candidate before changing the active model.

For reproduction, follow the [training and Docker commands](../ml/MODEL_CONTRACT.md) with fresh output directories. Record the model version, dataset hashes, database seed state and evaluation population with each run.
