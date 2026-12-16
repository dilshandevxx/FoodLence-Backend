"""FoodLence FastAPI application entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from app.db.session import check_db_health

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.model_version = None
    if settings.is_production and settings.ML_ENABLED:
        from app.nlp.model_loader import get_model_metadata, warm_up

        warm_up()
        application.state.model_version = get_model_metadata()["version"]
    yield


app = FastAPI(
    lifespan=lifespan,
    title=settings.PROJECT_NAME,
    description=(
        "AI-Based Food Label Scanner & Allergen Detection Backend "
        "(3NF PostgreSQL Knowledge Base + Pluggable NLP/ML Engine)"
    ),
    version=settings.VERSION,
    openapi_url=None if settings.is_production else "/openapi.json",
)

# Register structured global error handlers
register_exception_handlers(app)

# Security & observability middleware (outermost runs first)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware)

# Explicit CORS policy (never wildcard '*' combined with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_origin_regex=None if settings.is_production else settings.BACKEND_CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Accept"],
    expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
)

# Mount versioned API routes
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Health"])
async def root():
    return {
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "online",
        "environment": settings.ENVIRONMENT,
        "api_prefix": settings.API_V1_STR,
        "docs_url": None if settings.is_production else "/docs",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Lightweight liveness probe."""
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health/ready", tags=["Health"])
def readiness_check():
    """Deep DevOps readiness probe verifying PostgreSQL connectivity, KB counts, and analyzer mode."""
    try:
        db_status = check_db_health()
        counts = ("ingredients_count", "allergens_count", "additives_count", "ingredient_allergen_links")
        if any(db_status[key] == 0 for key in counts):
            return JSONResponse(
                status_code=503,
                content={"status": "degraded", "database": db_status, "reason": "Knowledge base incomplete"},
            )
        return {
            "status": "ready",
            "ml_model_version": getattr(app.state, "model_version", None),
            "environment": settings.ENVIRONMENT,
            "version": settings.VERSION,
            "engine_mode": "ml_hybrid" if settings.ML_ENABLED else "kb_deterministic",
            "database": db_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "degraded",
                "environment": settings.ENVIRONMENT,
                "version": settings.VERSION,
                "engine_mode": "ml_hybrid" if settings.ML_ENABLED else "kb_deterministic",
                "database": {
                    "connected": False,
                    "error": str(exc) if settings.DEBUG and not settings.is_production else "Database unreachable",
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
