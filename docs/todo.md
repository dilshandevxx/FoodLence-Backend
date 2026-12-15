# FoodLence Jira Completion Checklist

This checklist maps the current repository to Developer 3 Jira work items
FL-75 through FL-84. An item should only be moved to **Done** in Jira after
the evidence in its acceptance criteria has been collected.

## Status legend

- [DONE] **Done** -- verified in the repository or by the recorded audit
- [IN PROGRESS] **In progress** -- implementation or evidence exists, but acceptance is incomplete
- [TODO] **To do** -- not yet implemented or evidenced
- [BLOCKED] **Blocked / needs external evidence** -- requires database, dataset, API, or UAT evidence not present in the repository

## Current repository evidence

The current knowledge-base seed audit found:

- 186 standard ingredient rows
- 136 additive rows with E-numbers
- 322 unique seeded entities
- 96 curated aliases
- 150 allergen-source ingredients
- 0 unmapped allergen-source ingredients
- 0 orphan mapping slugs
- 0 duplicate ingredient slugs
- 0 duplicate additive slugs
- 0 duplicate E-numbers
- 0 empty ingredient or additive explanations

The implementation and documentation already present are mainly in:

- `knowledge_base_seed/`
- `app/db/`
- `app/knowledge_base/`
- `app/api/v1/endpoints/`
- `tests/`
- `KNOWLEDGE_BASE_GUIDE.md`

The counts above are repository evidence. PostgreSQL smoke-test output,
dataset files, UAT results, and API test results are still required as Jira
evidence where specified below.

## Execution order

1. Finish or formally evidence FL-75 and FL-77.
2. Implement and test FL-78 and FL-79.
3. Prepare the annotation dataset for FL-76 and FL-80.
4. Verify FL-81 and complete FL-82.
5. Run FL-83 UAT.
6. Finalize FL-84 documentation and attach all evidence to Jira.

---

## [IN PROGRESS] FL-75 -- Curate first 100 ingredient entities

**Jira status:** In Progress  
**Repository status:** The seed files contain enough entities and mappings, but
the first-100 subset has not been separately evidenced.

### Tasks

- ⬜ Select and freeze the first 100 canonical ingredient slugs.
- [DONE] Confirm every selected ingredient has a canonical name and explanation.
- [DONE] Add or verify useful synonyms and OCR/local aliases.
- [DONE] Confirm each allergen-source item has an allergen-group mapping.
- [DONE] Record the source authority (`FDA`, `EFSA`, `CODEX`, or `TEAM_REVIEW`)
      and curation note for every mapping.
- [TODO] Select and freeze the first 100 canonical ingredient slugs.
- [TODO] Export a review table containing slug, canonical name, aliases,
      allergen code, certainty, source, and note.
- [TODO] Attach the review table and SQL file links to FL-75.

### Acceptance evidence

- [BLOCKED] At least 100 reviewed entities -- the repository has 186 ingredient rows,
      but a separate first-100 review artifact is not present.
- [DONE] No empty explanations.
- [DONE] No orphan mapping slugs.
- [DONE] No duplicate slugs.
- [BLOCKED] SQL seed load succeeds -- PostgreSQL execution evidence is not present.
- [BLOCKED] `app/db/03_validation_and_smoke_test.sql` passes -- execution evidence is
      not present.

---

## [TODO] FL-76 -- Annotate 100 samples and scan 25 labels

**Jira status:** In Progress  
**Repository status:** No dedicated annotation or label-scan dataset was found
in the current repository.

### Tasks

- ⬜ Create a versioned annotation file under `ml/data/annotated/`.
- ⬜ Define a fixed annotation format before labeling.
- ⬜ Annotate 100 ingredient/OCR samples with canonical slug, allergen code,
      additive code where applicable, and confidence/review status.
- ⬜ Collect 25 food-label inputs from permitted sources or team-created
      examples.
- ⬜ Store raw label text and expected normalized entities.
- ⬜ Record expected allergen and safety outcomes.
- ⬜ Remove personal data, product-account data, and copyrighted label images
      that the team is not permitted to redistribute.
- ⬜ Add a validation script or test for row count and required fields.

### Acceptance evidence

- ⬜ Exactly or at least 100 annotated samples.
- ⬜ Exactly or at least 25 label cases.
- ⬜ Every row has required fields and a reviewer/status value.
- ⬜ Dataset README explains labels and provenance.
- ⬜ Annotation validation passes.

---

## [IN PROGRESS] FL-77 -- Curate remaining entities and additives

**Jira status:** To Do  
**Repository status:** Current seed files already contain 186 standard
ingredients and 136 additives, with non-empty explanations. Remaining work is
formal review, source traceability, and Jira evidence.

### Tasks

- [DONE] Compare the seed inventory against the project target list.
- [IN PROGRESS] Review all remaining 200+ planned entities and 60+ planned additives,
      avoiding duplicate slugs and E-numbers.
- [DONE] Verify E-number, canonical name, functional category, concern level,
      and explanation.
- [DONE] Verify sulfite coverage for E220-E228.
- [DONE] Verify ambiguous source mappings such as E322 lecithin are marked with
      appropriate certainty.
- [DONE] Add source URL/regulation references to the curation evidence.
- [DONE] Generate final inventory counts and unresolved-item list.

### Acceptance evidence

- [BLOCKED] Inventory meets the Jira count -- the repository audit found 136 additives,
      but the Jira wording requires confirming the remaining planned set.
- [DONE] No duplicate E-numbers or slugs.
- [DONE] No empty explanations.
- [DONE] Every allergen mapping has authority and note.
- [DONE] Seed scripts are idempotent.
- [BLOCKED] PostgreSQL smoke test passes -- execution evidence is not present.

---

## [IN PROGRESS] FL-78 -- Allergen engine exact and fuzzy fallback

**Jira status:** To Do  
**Repository status:** Matching-related modules and database functions exist;
the exact Jira acceptance scenarios need to be tested and evidenced.

### Tasks

- [IN PROGRESS] Verify exact canonical matching.
- [IN PROGRESS] Verify curated alias matching.
- [IN PROGRESS] Verify RapidFuzz/trigram fuzzy fallback.
- [IN PROGRESS] Verify E-number matching, including `E322` and `E220-E228`.
- [IN PROGRESS] Verify normalization of case, punctuation, percentages, and whitespace.
- [TODO] Define behavior for low-confidence and unknown matches.
- [TODO] Add focused tests for exact, alias, fuzzy, E-number, and unknown cases.
- [IN PROGRESS] Confirm returned entity slug, allergen group, certainty, score, and
      explanation are consistent.

### Acceptance evidence

- [BLOCKED] Focused matching tests pass -- no new Jira-focused test report is present.
- [BLOCKED] OCR typo examples such as `cas1en` have expected behavior -- runtime
      evidence is not present.
- [BLOCKED] No false success response is returned for unknown ingredients -- runtime
      evidence is not present.
- [TODO] Matching results are recorded in a test report.

---

## [IN PROGRESS] FL-79 -- Profile safety evaluation

**Jira status:** To Do  
**Repository status:** Safety functions and allergen-engine code exist; unit
coverage and scenario evidence must be completed.

### Tasks

- [IN PROGRESS] Test `definite` allergen => `unsafe`.
- [IN PROGRESS] Test `probable` allergen => `caution`.
- [IN PROGRESS] Test `possible` allergen => `caution`.
- [IN PROGRESS] Test precautionary statement => `caution`.
- [IN PROGRESS] Test profile-specific additive warning => `caution`.
- [IN PROGRESS] Test no matching allergen => `safe`.
- [IN PROGRESS] Test unmatched ingredient advisory behavior.
- [IN PROGRESS] Test the same scan against multiple profiles.
- [IN PROGRESS] Test cross-user profile isolation.
- [TODO] Add or update unit tests in `tests/test_allergen_engine.py` and the
      relevant profile/analyze test files.

### Acceptance evidence

- [BLOCKED] All safety scenarios pass -- execution evidence is not present.
- [BLOCKED] Safety result is deterministic -- execution evidence is not present.
- [BLOCKED] Profile isolation test passes -- execution evidence is not present.
- [TODO] Test output is attached to FL-79.

---

## [TODO] FL-80 -- Annotate 150 dataset samples

**Jira status:** To Do  
**Repository status:** Depends on the annotation format and dataset work from
FL-76.

### Tasks

- ⬜ Extend the validated annotation set from 100 to at least 150 samples.
- ⬜ Include noisy OCR examples and representative E-numbers.
- ⬜ Include samples covering all supported allergen groups.
- ⬜ Include positive, negative, ambiguous, and unmatched cases.
- ⬜ Obtain a second-person review for ambiguous labels.
- ⬜ Freeze a versioned dataset snapshot.

### Acceptance evidence

- ⬜ At least 150 valid annotated samples.
- ⬜ Required-field validation passes.
- ⬜ Label distribution is summarized.
- ⬜ Dataset version and provenance are documented.

---

## [IN PROGRESS] FL-81 -- Profiles CRUD API and history endpoint

**Jira status:** To Do  
**Repository status:** Profile and history endpoint files already exist; API
behavior, maximum-profile enforcement, and authorization need verification.

### Tasks

- [IN PROGRESS] Verify profile create, read, update, and delete endpoints.
- [IN PROGRESS] Enforce a maximum of five profiles per user.
- [IN PROGRESS] Verify a user cannot read, update, or delete another user's profile.
- [IN PROGRESS] Verify allergen and additive preferences persist correctly.
- [IN PROGRESS] Verify the history endpoint returns only the current user's scans.
- [TODO] Add endpoint tests for success, validation, authorization, and limit
      cases.
- [TODO] Update API schemas or documentation if response fields are incomplete.

### Acceptance evidence

- [BLOCKED] CRUD endpoint tests pass -- execution evidence is not present.
- [BLOCKED] Six-profile creation is rejected -- execution evidence is not present.
- [BLOCKED] Cross-user access is rejected -- execution evidence is not present.
- [BLOCKED] History filtering test passes -- execution evidence is not present.
- [TODO] Swagger/OpenAPI behavior matches the Jira contract.

---

## [TODO] FL-82 -- Test plan and pytest/end-to-end suite

**Jira status:** To Do  
**Repository status:** Existing pytest files cover several modules, but the
complete Jira test plan and end-to-end cases still need to be assembled.

### Tasks

- ⬜ Write a test matrix for matching, safety, profiles, history, and
      analysis.
- ⬜ Add unit tests for FL-78 and FL-79.
- ⬜ Add API integration tests for FL-81.
- ⬜ Add an end-to-end scenario:
      register/login -> create profile -> analyze label -> read history.
- ⬜ Include failure cases and unauthorized requests.
- ⬜ Document required database/environment setup.
- ⬜ Run the focused suite, then the full pytest suite.

### Acceptance evidence

- ⬜ Test plan is committed or linked.
- ⬜ Focused tests pass.
- ⬜ End-to-end test passes.
- ⬜ Full pytest result is recorded.
- ⬜ Known pre-existing failures are documented separately.

---

## [TODO] FL-83 -- User acceptance testing

**Jira status:** To Do  
**Repository status:** Not completed in the repository.

### Tasks

- ⬜ Prepare a short UAT questionnaire.
- ⬜ Recruit five volunteers with appropriate consent.
- ⬜ Do not collect medical diagnoses, passwords, private label photos, or
      unnecessary personal information.
- ⬜ Give each volunteer the same test scenarios.
- ⬜ Record task completion, confusing results, false positives, false
      negatives, and usability feedback.
- ⬜ Summarize findings and list corrective actions.
- ⬜ Attach anonymized UAT evidence to FL-83.

### Acceptance evidence

- ⬜ Five volunteers completed the agreed scenarios.
- ⬜ Questionnaire responses are summarized.
- ⬜ Issues are converted into Jira follow-up tasks where necessary.
- ⬜ No sensitive personal data is committed.

---

## [IN PROGRESS] FL-84 -- Curation and database documentation

**Jira status:** To Do  
**Repository status:** Substantial documentation exists in
`KNOWLEDGE_BASE_GUIDE.md` and `app/db/README.md`; final Jira evidence and
cross-checking are still required.

### Tasks

- [DONE] Document schema, migrations, seed order, and rollback commands.
- [DONE] Document allergen and additive source references.
- [DONE] Document certainty levels and safety rules.
- [DONE] Document exact, alias, and fuzzy matching behavior.
- [TODO] Document dataset format, annotation rules, and provenance.
- [IN PROGRESS] Document API contracts for profile, analysis, and history flows.
- [DONE] Add final validation commands and expected outputs.
- [TODO] Link the documentation and test evidence in Jira.

### Acceptance evidence

- ⬜ `KNOWLEDGE_BASE_GUIDE.md` is current.
- ⬜ `app/db/README.md` is current.
- ⬜ Seed and test commands are reproducible.
- ⬜ Documentation review has no unresolved placeholders.

---

## Final handoff checklist

- ⬜ All implementation changes are on the correct feature branch.
- ⬜ No secrets, database URLs, private user data, or unauthorized label
      images are committed.
- ⬜ `git diff --check` passes.
- ⬜ Focused tests pass.
- ⬜ Full test result is recorded.
- ⬜ PostgreSQL migration and smoke-test evidence is recorded.
- ⬜ Dataset counts and annotation evidence are attached to Jira.
- ⬜ Jira statuses are updated only after acceptance evidence is available.


