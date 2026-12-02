"""Version 1 API router aggregation."""

from fastapi import APIRouter, Depends

from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.dashboard import router as dashboard_router
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.research import router as research_router
from backend.app.core.auth import require_authenticated

api_v1_router = APIRouter()
api_v1_router.include_router(health_router, tags=["health"])
api_v1_router.include_router(auth_router)
api_v1_router.include_router(
    research_router,
    tags=["research"],
    dependencies=[Depends(require_authenticated)],
)
api_v1_router.include_router(
    dashboard_router,
    tags=["dashboard"],
    dependencies=[Depends(require_authenticated)],
)
