"""Version 1 API router aggregation."""

from fastapi import APIRouter

from backend.app.api.v1.dashboard import router as dashboard_router
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.research import router as research_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router, tags=["health"])
api_v1_router.include_router(research_router, tags=["research"])
api_v1_router.include_router(dashboard_router, tags=["dashboard"])
