"""Master API v1 router aggregating all domain endpoint routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import admin, admin_feedback, admin_kb, analyze, auth, history, ingredients, profiles
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(admin_kb.router)
api_router.include_router(admin_feedback.router)
api_router.include_router(profiles.router)
api_router.include_router(ingredients.router)
api_router.include_router(analyze.router)
api_router.include_router(history.router)


@api_router.get("/status", tags=["Status"])
def api_status() -> dict[str, str]:
    """Return lightweight API v1 service status and version metadata."""
    return {
        "status": "active",
        "service": settings.PROJECT_NAME,
        "api_version": "v1",
        "version": settings.VERSION,
    }
