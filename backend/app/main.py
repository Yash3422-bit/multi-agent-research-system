"""FastAPI application entrypoint with database persistence and background worker."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1 import api_v1_router
from backend.app.core.auth import LoginFailureTracker, resolve_signing_key
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import create_db_engine, create_session_factory
from backend.app.core.logging import configure_logging
from backend.app.middleware.security import (
    RateLimitMiddleware,
    RequestLoggingMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
    register_exception_handlers,
)
from backend.app.models import Base
from backend.app.repositories.research_repository import ResearchRepository
from backend.app.services.research_service import ResearchService
from backend.app.services.worker import ResearchWorker


def create_app(
    settings: Settings | None = None,
    *,
    start_worker: bool | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved = settings or get_settings()
    configure_logging()

    engine = create_db_engine(resolved.database_url)
    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    repository = ResearchRepository(session_factory)
    service = ResearchService(repository)
    should_run_worker = (
        resolved.run_embedded_worker if start_worker is None else start_worker
    )
    worker = ResearchWorker(repository=repository, settings=resolved)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if should_run_worker:
            worker.start()
        try:
            yield
        finally:
            if should_run_worker:
                worker.stop()
            engine.dispose()

    app = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    app.state.settings = resolved
    app.state.db_engine = engine
    app.state.session_factory = session_factory
    app.state.research_repository = repository
    app.state.research_service = service
    app.state.research_worker = worker
    app.state.auth_signing_key = resolve_signing_key(resolved)
    app.state.login_tracker = LoginFailureTracker()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=resolved.auth_enabled,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "Last-Event-ID", "Authorization"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        RequestSizeLimitMiddleware,
        max_body_bytes=resolved.max_request_body_bytes,
    )
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=resolved.rate_limit_requests,
        window_seconds=resolved.rate_limit_window_seconds,
    )
    app.add_middleware(RequestLoggingMiddleware)

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=resolved.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "service": resolved.app_name,
            "version": resolved.app_version,
            "docs": "/docs",
            "health": f"{resolved.api_v1_prefix}/health",
            "ready": f"{resolved.api_v1_prefix}/ready",
        }

    return app


app = create_app()
