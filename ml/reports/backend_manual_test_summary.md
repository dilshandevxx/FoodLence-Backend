# FoodLence Backend Test Summary

**Run date:** 15 December 2026  
**Purpose:** Record local Swagger checks and the automated pytest result shared during backend verification.

## Automated tests

- Full command: `python -m pytest -q`
- Result: **78 passed, 0 failed** in 268.65 seconds.
- Pytest emitted one non-blocking `PytestCacheWarning` because Windows could not create an existing `.pytest_cache` path.

## Manual API checks

Checks were run locally through Swagger with the Dockerized API and PostgreSQL database.

| Check | Observed result |
|---|---|
| Knowledge-base loading | 323 ingredient records present after loading the seed SQL files. |
| Known ingredient matching | Wheat flour, milk powder, and salt matched; `unmatched_count` was 0. |
| Profile-specific allergen evaluation | Wheat and milk on the test profile produced two definite `unsafe` findings. A profile with no selected allergens had no findings for the same ingredients. |
| Precautionary statement | “May contain milk” produced a Milk finding with `is_precautionary: true` and `finding: caution`. The phrase `milk` matched `Cow Milk` via fuzzy matching at 0.5556 and was marked low confidence. |
| Declared “Contains” statement | “Contains: milk” was treated as non-precautionary and produced an `unsafe` Milk finding for the test profile. |
| Avoided additive | Sodium benzoate (`e211_sodium_benzoate`) matched and produced a `caution` finding after it was added to the test profile’s avoided additives. |
| No matching allergen control | Rice flour and salt matched with no findings; the profile-specific result was `safe`. |
| Unknown ingredient | An unmatched phrase produced an overall `caution`, not `safe`. |
| ML hybrid path | `/health/ready` reported `ml_hybrid`. The model version was `0.3.1-taxonomy116-recall-calibrated-linearsvc`. |
| OCR typo recognition | `wheatt flour` resolved to `wheat_flour` with `match_method: model`, score 0.919; the test profile received an `unsafe` Wheat finding. |

## Scope and limitations

- These checks confirm local API behavior for the cases listed above. They do not establish production readiness or real-world safety performance.
- Only one noisy OCR spelling was checked manually. Broad model accuracy requires evaluation on an independent, human-reviewed test set.
- `model_confidence` in responses should not be interpreted as a complete measure of food-safety certainty; exact knowledge-base matching and model classification are different match paths.
- No deployment, load, security, or independent clinical/regulatory validation was performed as part of these checks.
