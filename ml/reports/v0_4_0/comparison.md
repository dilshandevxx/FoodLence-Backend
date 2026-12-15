# FoodLence v0.4.0 internal evaluation

## Local activation and regression checks

On 16 December 2026 the backend and standalone inference defaults changed to v0.4.0. Docker reported a successful API reload. The full pytest run against local Docker PostgreSQL passed all 79 cases in 73.98 seconds with the pytest cache disabled. The scan, family matrix and history isolation test ran in both deterministic and ML modes.

FastAPI TestClient inside the backend container returned the v0.4.0 version without model overrides. The unknown input returned caution and the rice flour and salt control returned safe for the test profile. The verification transaction was rolled back. See the [model contract](../../MODEL_CONTRACT.md) for rollback settings.

The candidate restores 116 output classes. Version 0.3.1 could only predict 37. A shared temperature adjusts the confidence of the new classifier while preserving its highest scoring label. The gain over 0.3.1 reflects the broader classifier and its training data. Temperature scaling alone cannot improve argmax F1.

## Model results

The same 482 internal rows cover 110 of the 116 approved classes. Scores average over represented classes. Allergen recall measures the correct ingredient slug across 51 allergen classes.

| Version | Output classes | Macro-F1 | Allergen recall |
|---|---:|---:|---:|
| 0.2.1 | 116 | 0.9882 | 0.9799 |
| 0.3.1 | 37 | 0.2928 | 0.1569 |
| 0.4.0 | 116 | 0.9801 | 0.9799 |

Version 0.4.0 made four errors. Two buttermilk mentions were predicted as textured vegetable protein. The other confusions were sodium citrate with sodium nitrate and wheat flour with wheat grain. See the [confusion matrix](../../models/v0_4_0/confusion_matrix.png) and [index](../../models/v0_4_0/confusion_matrix_class_index.csv).

## Calibration and limitations

The classifier used 1,721 rows for fitting and 432 for global temperature scaling, drawn only from the training split. Seed 5104 kept Roboflow filename families together within that partition. No augmented rows were used. The calibration rows covered 63 classes. The remaining 53 classes rely entirely on the shared temperature of 0.17454.

Validation macro-F1 was 0.9575. Validation log loss fell from 2.9703 for softmax of raw margins to 0.0902 after scaling. At the existing 0.90 threshold, 453 of 485 in-scope validation rows were accepted, including one error. Eight of 62 out-of-scope validation rows and six of 64 out-of-scope test rows also cleared the threshold. This is a model-only diagnostic before database precedence. High confidence cannot establish that an ingredient belongs to the taxonomy.

The test set was reused. Of 482 approved test rows, 433 repeat normalized training phrases. Restricting to filename families absent from training and validation leaves 66 approved rows with macro-F1 0.9444. Filename separation cannot establish product independence. The source CSV marks rows reviewed. This run did not independently verify those labels.

## Backend results

The Docker analyzer used v0.4.0 for 546 inputs. The same 532 single-segment rows were scored across 156 labels for both hybrid runs. Fourteen multi-segment rows were excluded.

| Hybrid version | Macro-F1 | Allergen recall | Unmatched |
|---|---:|---:|---:|
| 0.3.1 | 0.7583 | 0.8762 | 76 |
| 0.4.0 | 0.8678 | 0.9762 | 27 |

Warm local CPU probability prediction took 1.17 ms at p95 across 482 individual calls. This excludes database and HTTP time. In a temporary API session the milk precaution and unknown ingredient returned caution. Rice flour and salt returned safe for the test profile. The database transaction was rolled back. The model classified the typo 'wheatt flour' as wheat_flour at 0.9967.

The internal model and hybrid scores exceed the 0.85 macro-F1 target. Version 0.4.0 is the local backend default. Independent product validation, imported-label bias evaluation and investigation of confident out-of-scope predictions remain open.

See [training diagnostics](../../models/v0_4_0/diagnostics.json) and [hybrid results](hybrid_pipeline_evaluation.md).
