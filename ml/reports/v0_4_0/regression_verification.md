# Task 09 regression verification

**Passed locally on 16 December 2026 at commit `99a3a6a`.** The full suite passed 86 tests in 73.20 seconds. No tests failed or were skipped. The run used the local OCR datasets and the Compose PostgreSQL database on `127.0.0.1:5432`. The database held 323 ingredients, 10 allergen groups and 137 additives.

## Backend

The running HTTP service returned `healthy` at `/health` and `ready` at `/health/ready` with a database connection and `ml_hybrid` enabled. The suite exercised both ML and deterministic modes, profile handling, family results, history isolation, authentication, dataset workflows and candidate retraining with test data.

Five additional FastAPI TestClient requests used a temporary profile with MILK and WHEAT selected. All returned HTTP 201 with model version `0.4.0-taxonomy116-temperature-linearsvc`. The transaction was rolled back and the temporary user's absence was verified.

| Ingredient text after the heading | Expected and observed result | Evidence | Elapsed ms |
|---|---|---|---:|
| wheat flour, milk powder, salt | unsafe | Three exact matches | 3932.6 |
| wheatt flour, salt | unsafe | Model matched the typo to wheat_flour | 140.7 |
| rice flour. May contain milk. | caution | Precautionary finding | 127.9 |
| rice flour, salt | safe | Two exact matches | 123.5 |
| zzzqvx | caution | One unmatched phrase | 119.3 |

The first request was much slower. Measure startup and first-use model loading separately before deployment. These five timings include application and database work in a local test transaction. They exclude mobile capture, OCR and network travel and are too few to establish an API percentile.

## Classifier

The saved 116-class bundle reproduced the [internal reference results](../../models/v0_4_0/final_evaluation_report.json) on 482 phrases covering 110 classes. Macro-F1 was 0.9801 and accuracy was 0.9917. All probability rows summed to one within numerical tolerance. The highest-probability label matched the classifier prediction on every row.

| Warm single-phrase CPU calls | Calls | Median ms | p95 ms | Target |
|---|---:|---:|---:|---|
| predict | 482 | 0.88 | 1.44 | Below 50 ms |
| predict_proba | 482 | 0.90 | 1.40 | Below 50 ms |

The [internal evaluation limitations](comparison.md) still apply. Repeated phrases and prior reuse of the test split prevent an independent product accuracy claim. No mobile or external benchmark evaluation was performed.

## Repeat the suite

Use a development environment with the local datasets and seeded PostgreSQL service. Set the process environment variable `DATABASE_URL` to the local Compose database before running pytest. Confirm the host is loopback because the integration suite creates and removes test accounts. Enable ML and select `ml/models/v0_4_0/ingredient_classifier.joblib`.

```powershell
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('foodlence-regression-' + [guid]::NewGuid().ToString('N'))
python -B -m pytest -q -p no:cacheprovider --tb=short --basetemp=$tmp
```

The recorded run also used `--disable-warnings` to suppress the warning summary. The additional five requests and real-model timings were separate checks outside pytest.
