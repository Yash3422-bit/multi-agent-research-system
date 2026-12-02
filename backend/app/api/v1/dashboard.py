"""Dashboard summary statistics endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from backend.app.schemas.research import DashboardStatsResponse

router = APIRouter()


@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
async def get_dashboard_stats(request: Request) -> DashboardStatsResponse:
    """Return real database-backed research statistics and recent activity."""
    service = request.app.state.research_service
    return service.get_dashboard_stats()
