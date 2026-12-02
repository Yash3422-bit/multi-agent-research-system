"""Health and readiness probe checks for database, Ollama, model, and Tavily config."""

from __future__ import annotations

import httpx
from sqlalchemy import Engine

from backend.app.core.config import Settings
from backend.app.core.database import check_database_health
from backend.app.schemas.research import DependencyStatus, ReadyResponse


async def check_ollama(settings: Settings) -> tuple[DependencyStatus, DependencyStatus]:
    """Check whether Ollama is reachable and the configured model is available."""
    tags_url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(tags_url)
            resp.raise_for_status()
            payload = resp.json()
    except Exception:
        return (
            DependencyStatus(status="unavailable", detail="Ollama service is not reachable."),
            DependencyStatus(status="unavailable", detail="Cannot verify model while Ollama is unreachable."),
        )

    models = [
        str(item.get("name", ""))
        for item in payload.get("models", [])
        if isinstance(item, dict)
    ]
    configured = settings.ollama_model
    has_model = any(
        name == configured or name.startswith(f"{configured}:") or configured == name.split(":")[0]
        for name in models
    )
    ollama_status = DependencyStatus(status="ok", detail="Ollama service reachable.")
    if has_model:
        model_status = DependencyStatus(status="ok", detail=f"Model '{configured}' is available.")
    else:
        model_status = DependencyStatus(
            status="unavailable",
            detail=f"Model '{configured}' not found in Ollama.",
        )
    return ollama_status, model_status


def check_tavily_config(settings: Settings) -> DependencyStatus:
    """Verify Tavily API key presence without exposing secret material."""
    if settings.has_tavily_key():
        return DependencyStatus(status="ok", detail="Tavily API key configured.")
    return DependencyStatus(
        status="unconfigured",
        detail="TAVILY_API_KEY is missing or placeholder.",
    )


def check_database(engine: Engine | None) -> DependencyStatus:
    """Verify database connectivity without leaking connection strings."""
    if engine is None:
        return DependencyStatus(status="unavailable", detail="Database engine not initialized.")
    ok, detail = check_database_health(engine)
    return DependencyStatus(status="ok" if ok else "unavailable", detail=detail)


async def evaluate_readiness(settings: Settings, engine: Engine | None = None) -> ReadyResponse:
    """Aggregate readiness checks across DB, Ollama, model, and Tavily configuration."""
    db_status = check_database(engine)
    ollama_status, model_status = await check_ollama(settings)
    tavily_status = check_tavily_config(settings)
    checks = {
        "database": db_status,
        "ollama": ollama_status,
        "ollama_model": model_status,
        "tavily": tavily_status,
    }
    all_ok = all(item.status == "ok" for item in checks.values())
    return ReadyResponse(status="ready" if all_ok else "degraded", checks=checks)
