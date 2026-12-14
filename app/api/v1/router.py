"""Master API v1 router aggregating all domain endpoint routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import analyze, auth, history, ingredients, profiles

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(profiles.router)
api_router.include_router(ingredients.router)
api_router.include_router(analyze.router)
api_router.include_router(history.router)
