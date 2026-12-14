"""FoodLence FastAPI application entrypoint."""
from __future__ import annotations

import logging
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

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "AI-Based Food Label Scanner & Allergen Detection Backend "
        "(3NF PostgreSQL Knowledge Base + Pluggable NLP/ML Engine)"
    ),
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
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
        "docs_url": "/docs",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Lightweight liveness probe."""
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health/ready", tags=["Health"])
async def readiness_check():
    """Deep DevOps readiness probe verifying PostgreSQL connectivity, KB counts, and analyzer mode."""
    try:
        db_status = check_db_health()
        return {
            "status": "ready",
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
