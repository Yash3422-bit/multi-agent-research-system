"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from backend.app.schemas.research import HealthResponse, ReadyResponse
from backend.app.services.health_service import evaluate_readiness

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request) -> HealthResponse:
    """Return basic service liveness."""
    settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
    )


@router.get("/ready", response_model=ReadyResponse)
async def readiness_check(request: Request):
    """Verify database, Ollama, model availability, and Tavily API key configuration."""
    settings = request.app.state.settings
    engine = getattr(request.app.state, "db_engine", None)
    readiness = await evaluate_readiness(settings, engine=engine)
    status_code = 200 if readiness.status == "ready" else 503
    return JSONResponse(status_code=status_code, content=readiness.model_dump())
