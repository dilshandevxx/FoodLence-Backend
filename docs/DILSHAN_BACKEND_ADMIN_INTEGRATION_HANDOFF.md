# Dilshan — Backend Work for Admin Dashboard Integration

**Owner:** Dilshan (`dilshandevxx`)  
**Repository:** `FoodLence-Backend`  
**Related repository:** `FoodLence-Admin`  
**Purpose:** Finish the backend API capabilities needed by the current admin dashboard, then verify the dashboard against those APIs. This handoff describes backend work; it does not authorize production deployment or data changes.

## Product rules

- Mobile scans must continue returning immediately. Administrator review is asynchronous and must never block or change a scan response.
- Backend authorization is mandatory for every `/api/v1/admin/*` route. Hiding a UI control is not access control.
- A model prediction, a user's report, an administrator's review decision, and an independently verified label are different things. Do not merge or relabel them as ground truth.
- Reviewing feedback must not automatically retrain a model or modify the knowledge base. Those are separate, explicitly reviewed workflows.
- Do not return full OCR blocks, passwords, tokens, or unnecessary user-identifying data from admin endpoints.
- Do not add a database migration unless the existing schema cannot support a required feature. Do not run migrations against production as part of this task.

## Repository inspection completed

The admin repository is at merged commit `9fa39de` when this handoff was prepared. Its README and source include:

- Overview and readiness views.
- User search, account details, and controlled activation/deactivation.
- Daily scan activity and a latest-ten recent-scan summary in overview.
- Prediction monitoring with date range, model version, low-score/unmatched filters, and pagination.
- Feedback status queues, review dialog, canonical-ingredient selection, reason capture, and conflict handling.
- Knowledge-base management and change history.
- Model-quality pages driven by imported evaluation snapshots and confusion matrices.
- Playwright browser tests and documented lint/test/build commands.

The dashboard changes already made should be reviewed and preserved. Do not rebuild these screens. The current dashboard README identifies the backend follow-up needed; the frontend source also confirms that feedback confidence is displayed as unavailable and prediction text search is limited to the currently loaded page.

The backend currently has the protected admin router and `GET /api/v1/admin/overview`, `GET /api/v1/admin/predictions`, user operations, knowledge-base endpoints, and feedback endpoints. Migration `0008_prediction_feedback` stores reports and review decisions. Existing feedback API supports only status and page filters. Existing overview returns aggregates and the latest ten recent scans, not a searchable scan history.

## Task 1 — Extend feedback queue data and filters

### Current code to inspect

- `app/api/v1/endpoints/admin_feedback.py`
- `app/schemas/feedback.py`
- `app/db/alembic/versions/0008_prediction_feedback.py`
- `tests/test_admin.py`
- Admin client/page: `FoodLence-Admin/src/api/admin.js` and `src/pages/FeedbackPage.jsx`

### Required change

Extend the existing admin feedback list endpoint without breaking its current status tabs, pagination, or response fields:

`GET /api/v1/admin/feedback`

Add bounded, optional server-side filters for:

- Submitted date/time range (`created_from`, `created_to`, timezone-aware ISO-8601; reject reversed ranges).
- Predicted ingredient (prefer a stable ingredient ID or exact slug; validate length and avoid unsafe SQL construction).
- Prediction score range (`min_score`, `max_score`, each in `[0,1]`; reject `min_score > max_score`).
- Optional search over the short detected phrase and report text only if needed by the dashboard. Bound query length and escape/parameterize it. Do not search full raw OCR text.

Apply all filters **before** pagination. Keep page size capped at the existing 20 records, or define and document a similarly small hard limit. Return the total matching count (or an equivalent stable pagination indicator) so the UI can show reliable page counts. Clarify whether status counts represent all records or the filtered result set and keep that behavior consistent and documented.

Return the fields the current feedback detail screen needs when they actually exist in stored records:

- Best stored match's ingredient ID, slug, and display name.
- Best stored match score and match method (null where no match exists).
- Reviewed ingredient ID and display name for accepted reports (null otherwise).
- Existing report, status, timestamps, review reason, scan identifier, short detected phrase, precautionary flag, and recorded model version.

Do not infer a missing confidence score from a current model. Report stored values only. Continue limiting the phrase length and omit the full OCR label. Do not include reporter email or account details.

### Acceptance checks

- Existing status-only requests and current dashboard review flow remain backward compatible.
- Each filter works alone and in combination; invalid ranges return a validation response.
- Filtering is performed in SQL before pagination; results and count agree at page boundaries.
- Missing match/score/reviewed-label data is represented as `null`, not a fabricated value.
- Regular users and unauthenticated callers are denied; admin responses remain `Cache-Control: no-store`.
- A report accepted concurrently by another admin still yields the existing conflict behavior and cannot be overwritten.

## Task 2 — Add paginated admin scan history

Create a protected, read-only endpoint:

`GET /api/v1/admin/scans`

Use the existing `require_admin` dependency and established API error conventions. Support a bounded page/page-size and useful filters, at minimum:

- Date window, with an enforced maximum lookback.
- Safety result (`safe`, `caution`, `unsafe`).
- Engine mode / processing mode if stored by the deployed schema.
- Recorded model version, including a documented way to filter rows without a recorded version if useful.
- Low-confidence flag.
- Optional scan ID or bounded product-name search if needed by the dashboard.

Return only dashboard-safe summary fields, such as scan ID, scan time, product name when available, safety result, low-confidence flag, processing duration, engine mode, recorded model version, and aggregate mention/matched/unmatched counts. Do **not** return `raw_ocr_text`, full ingredient text, access tokens, or profile/allergen data. If even product name is unnecessary, omit it.

Use stable deterministic ordering (timestamp plus scan ID). Apply filters before pagination and return a total count or `has_more`. Validate filter values and maximum page size. Use bound SQL parameters; never interpolate user search strings into SQL.

### Acceptance checks

- Only admins can call the endpoint.
- Page size, maximum date range, and query lengths are bounded.
- Pagination has no duplicates or gaps for a stable dataset.
- Tests prove that raw OCR text and user profile data are not present in the response.
- Filters compose correctly, including date range plus engine/model version.
- No schema migration is added unless a documented schema limitation requires one.

## Task 3 — Improve prediction monitor server-side search

The existing prediction endpoint already filters by date window, model version, signal type, and page. The dashboard currently filters the loaded page's text locally. Add a bounded optional `q` query to `GET /api/v1/admin/predictions` only if the frontend is updated to use it. Search the already privacy-filtered phrase, slug, and match method; do not search or expose full OCR text. Apply it before pagination and return a count that lets the dashboard paginate filtered results correctly.

Keep the response language careful: low-score and unmatched records are **investigation signals**, not confirmed model errors. Do not change the safety outcome or rescore historical scans at request time.

## Task 4 — API tests and contract documentation

Add focused tests in the repository's existing test framework, preferably extending `tests/test_admin.py` or adding a dedicated `tests/test_admin_reporting.py`:

- Authentication and role checks for every new/extended route.
- Date, score, model, status, and search filter validation.
- Combined filtering and pagination/count correctness.
- Empty result and null score/label behavior.
- Stable ordering and repeated-page behavior.
- Privacy checks proving full OCR and unnecessary account/profile fields are absent.
- Feedback review conflict and accepted/rejected response behavior remains unchanged.
- Non-admin access is denied even if a caller manually invokes the route.

Update the API documentation or a concise backend admin API document with query parameters, response fields, limits, null semantics, permissions, and example requests. Keep the OpenAPI schema accurate through FastAPI route/schema definitions.

## Task 5 — Verify Dilshan's admin dashboard work against the backend

After backend changes are ready:

1. Review the admin repo's current merged code and tests before changing frontend files. Preserve completed UI work.
2. Wire feedback filters and the returned score/method/reviewed ingredient into the feedback page. Replace the current “Confidence unavailable” placeholder only when the API returns a real stored score; show “Unavailable” otherwise.
3. Add/use the new paginated scan-history route for the scan activity/history screen. Keep overview aggregate charts on their existing endpoint.
4. Move prediction search to the server if implementing Task 3; clearly label any local-only filter if not.
5. Verify the complete feedback flow using disposable development data: submit reports for separate mentions, accept one with an active canonical ingredient, reject another, then confirm persisted decisions, reasons, timestamps, and admin attribution after reload.
6. Verify no dashboard review action delays or changes the mobile scan response.
7. Run backend tests and the admin repo's documented `npm run lint`, `npm test`, and `npm run build`. Report actual results; do not claim a command passed if it was not run.

## Suggested PRs

1. **Backend PR:** feedback filter/fields, scan-history endpoint, optional prediction search, API tests, and contract documentation. Keep migrations out unless demonstrably necessary.
2. **Admin PR:** consume the new contracts, add filter controls and scan history, and retain safe loading/error/empty/conflict behavior.
3. **Integration verification:** document local end-to-end results and any remaining deployment configuration. Do not deploy automatically.

## Completion report required

In the PR description, report:

- Routes and response fields added or changed.
- Any schema migration and why it was needed (or state that none was needed).
- Privacy and authorization checks performed.
- Backend and admin test/lint/build commands with actual results.
- End-to-end feedback and scan-history behavior verified with disposable test data.
- Any unsupported dashboard request or remaining limitation.

Do not stage, commit, or push on behalf of the repository owner.
