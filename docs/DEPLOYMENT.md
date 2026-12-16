# FoodLence backend deployment

## Railway

Use the backend repository root and its Dockerfile. The following are **Railway service variables**. The `FOODLENCE_*` names further below belong to the separate Compose setup.

| Variable | Value |
|---|---|
| `ENVIRONMENT` | `production` |
| `DEBUG` | `false` |
| `SECRET_KEY` | Generate a private signing key once using `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep the same value across restarts. |
| `DATABASE_URL` | Your private Neon PostgreSQL URL with TLS enabled |
| `ML_ENABLED` | `true` |
| `BACKEND_CORS_ORIGINS` | `[]` for native mobile only, or a JSON array of approved browser origins |
| `RESEND_API_KEY`, `EMAIL_FROM` | Both required for password recovery. Use a verified sender. |
| `GOOGLE_CLIENT_ID` | Intended Google OAuth audience for Google sign-in |

Leave the start command unset so Docker uses the supplied port. Configure [Railway health checks](https://docs.railway.com/deployments/healthchecks) at `/health/ready`. Check the Neon migration revision against the repository head before release. Back up the intended database and review any pending migration. The image does not automatically migrate or seed a database.

Confirm the public HTTPS readiness response reports `production`, `ml_hybrid`, the expected model version and knowledge base counts. Give Flutter the HTTPS origin without `/api/v1`. Do not upload local environment files.

## Standalone Compose host

Use [compose.production.yml](../compose.production.yml) on a Docker host with an existing PostgreSQL database and an HTTPS reverse proxy. Run commands from the backend root. The production file stands alone. The default Compose file is for local development and mounts the working tree.

## 1. Configure the host

Copy [.env.production.example](../.env.production.example) to the ignored file `.env.production` and restrict access to the deployment operator. Alternatively inject the same variables from the host secret store. Keep the signing key stable across restarts. Avoid printing resolved Compose configuration in shared logs.

| Variable | Setting |
|---|---|
| FOODLENCE_SECRET_KEY | Generate a fresh signing key once with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| FOODLENCE_DATABASE_URL | PostgreSQL URL accessible from the container. Use your provider's TLS settings. Localhost inside a container refers to the container itself. |
| FOODLENCE_CORS_ORIGINS | Use `'[]'` for native mobile only. For Flutter web list the exact browser origins, for example `'["https://app.example.org"]'`. |
| FOODLENCE_TAG | Use a unique release tag such as the deployed Git commit ID. Keep the previous image for rollback. |
| FOODLENCE_PORT | Loopback port on the host, default 8080. Point the reverse proxy here. |
| FOODLENCE_ML_ENABLED | Defaults to true. False selects database-only matching. |
| FOODLENCE_RESEND_API_KEY and FOODLENCE_EMAIL_FROM | Configure a provider key and verified sender before enabling password recovery. Without the key, production reset requests return 503. |
| FOODLENCE_GOOGLE_CLIENT_ID | Configure the intended Google OAuth audience if Google login is offered. |

## 2. Build and check the database

```sh
docker compose --env-file .env.production -f compose.production.yml config --quiet
docker compose --env-file .env.production -f compose.production.yml build backend
docker compose --env-file .env.production -f compose.production.yml run --rm --no-deps backend python -m alembic -c app/db/alembic.ini current
docker compose --env-file .env.production -f compose.production.yml run --rm --no-deps backend python -m alembic -c app/db/alembic.ini heads
```

Confirm the target database and back it up before applying schema changes. If behind, review the migrations and run the following once with an authorized migration account.

```sh
docker compose --env-file .env.production -f compose.production.yml run --rm --no-deps backend python -m alembic -c app/db/alembic.ini upgrade head
```

For an empty database, follow the [knowledge base seed instructions](KNOWLEDGE_BASE_GUIDE.md) from a trusted checkout with PostgreSQL tools. Load allergens, additives, ingredients and mappings in that order. The runtime image excludes the seed folder. Check the results against the intended seed revision. Nonzero counts alone cannot verify completeness.

## 3. Start and verify

```sh
docker compose --env-file .env.production -f compose.production.yml up -d --no-build --wait
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/health/ready
```

Adjust the port if overridden. Expect `ready`, `production`, `ml_hybrid` and `0.4.0-taxonomy116-temperature-linearsvc` with the default model. The worker warms the model during startup. An unreadable model prevents ML-enabled startup. Database failure or empty ingredient, allergen, additive or mapping tables cause readiness to return 503. Liveness alone checks only that the process responds.

Route HTTPS traffic through the host proxy. From the Flutter project, build with `flutter build apk --dart-define=API_BASE_URL=https://api.example.org` using your real origin. The app appends `/api/v1` itself. Check saved backend overrides on previously configured devices. Verify sign-in, profile selection, a camera scan, precautionary warnings and history on a phone. Verify password recovery and Google sign-in separately if enabled.

For rollback, restore the prior compatible image tag and configuration, then repeat the start command with `--force-recreate`. Check schema compatibility first. Database-only operation is available by setting `FOODLENCE_ML_ENABLED=false` and recreating the service. Verify `kb_deterministic` in readiness.

## Local verification on 16 December 2026

The full local regression suite passed 99 tests in 72.33 seconds. A separate production-mode image ran as a non-root user with a read-only application directory and no source mounts. Dependency checks passed. Alembic current and head both reported `0006_expand_ml_model_version`. Uvicorn returned HTTP 200 for liveness and readiness and 404 for interactive docs. The local seed had 323 ingredients, 10 allergen groups, 137 additives and 165 ingredient-allergen links.

FastAPI TestClient accepted the Flutter scan fields with Android and ML Kit values. The exact allergen, noisy wheat, precautionary milk, neutral control and unknown phrase checks passed for the test profile. The transaction was rolled back. The first scan after warm-up took 220 ms in that run, excluding startup. Allowed and unlisted web origins produced the expected preflight results.

This was a local rehearsal. Public hosting, TLS, external email, Google OAuth, device testing and production load remain unverified. The independent product benchmark is still pending.
