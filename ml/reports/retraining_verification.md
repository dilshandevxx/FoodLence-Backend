# Retraining verification

On 16 December 2026 a read-only query of local Docker PostgreSQL returned 34 ingredient mentions from 14 scans. A second query matched the exported records. All entries were pending. Validation refused the queue as training input. The local export is ignored by Git.

## Isolated candidate test

The integration test replaced the log fetch with a test fixture. It used one simulated correction alongside 2,153 existing training rows marked reviewed. The fixture is never written to the real queue. Deduplication by source and normalized phrase produced 2,000 rows. Of those, 1,599 were used for fitting and 72 for global temperature calibration. The split excluded 329 reserved rows to avoid overlap. Training and calibration shared zero source families and zero normalized phrases.

Calibration covered 29 classes. The candidate exported 116 output classes, a version file and a JSON report. Reloading the temporary bundle through the inference module mapped the fixture phrase `wheatt flour` to `wheat_flour`. This checks the software path only. It provides no independent accuracy estimate. All seven deployed v0.4.0 file hashes remained unchanged.

## Repeat the checks

Run from the repository root with the training dependencies and local OCR splits installed.

```powershell
python -m pytest -q tests/test_retraining.py tests/test_nlp_pipeline.py
```

The run passed 14 tests. To export another queue, choose an unused file name. Use the same local database when validating completed reviews. The host training environment needs a PostgreSQL `DATABASE_URL` for that database.

```powershell
docker compose exec -T backend python -m ml.training.retrain_from_inference_logs --export-review-queue --queue-output ml/data/retraining/next_queue.csv
python -m ml.training.retrain_from_inference_logs --reviews ml/data/retraining/reviewed_labels.csv
```

Save a separate reviewed CSV with the original scan and ingredient IDs, a real reviewer, an approved slug in `approved_label` and `annotation_status` set to `reviewed` only for confirmed corrections. The benchmark image review is separate. Never copy predictions into approval fields automatically.

The second command still needs genuine reviewed scan records for a live run. It writes timestamped candidate files under `ml/models/retrained/`. Check product overlap, validation thresholds, holdout performance and calibration before considering deployment. Scan IDs alone cannot establish independent products.
