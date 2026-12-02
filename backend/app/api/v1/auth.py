"""Session authentication endpoints for protecting single-workspace deployments."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status

from backend.app.core.auth import (
    create_session_token,
    is_request_authenticated,
    verify_access_key,
)
from backend.app.core.config import Settings
from backend.app.schemas.research import AuthLoginRequest, AuthStatusResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/status", response_model=AuthStatusResponse)
async def get_auth_status(request: Request) -> AuthStatusResponse:
    """Return whether auth is enabled and whether the current caller is authenticated."""
    settings: Settings = request.app.state.settings
    return AuthStatusResponse(
        auth_enabled=settings.auth_enabled,
        authenticated=is_request_authenticated(request),
        configured=(not settings.auth_enabled) or settings.has_valid_auth_config(),
    )


@router.post("/login", response_model=AuthStatusResponse)
async def login(
    payload: AuthLoginRequest,
    request: Request,
    response: Response,
) -> AuthStatusResponse:
    """Validate access key and issue an HttpOnly session cookie."""
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled:
        return AuthStatusResponse(auth_enabled=False, authenticated=True, configured=True)

    if not settings.has_valid_auth_config():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is enabled but APP_ACCESS_KEY is missing or insecure.",
        )

    tracker = request.app.state.login_tracker
    client_id = _client_key(request)
    if tracker.is_blocked(client_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait a minute and retry.",
        )

    if not verify_access_key(payload.access_key, settings.auth_access_key):
        tracker.record_failure(client_id)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access key.",
        )

    tracker.clear(client_id)
    token = create_session_token(
        request.app.state.auth_signing_key,
        settings.auth_session_ttl_seconds,
    )
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        max_age=settings.auth_session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.auth_cookie_secure,
        path="/",
    )
    return AuthStatusResponse(auth_enabled=True, authenticated=True, configured=True)


@router.post("/logout", response_model=AuthStatusResponse)
async def logout(request: Request, response: Response) -> AuthStatusResponse:
    """Clear the session cookie."""
    settings: Settings = request.app.state.settings
    response.delete_cookie(key=settings.auth_cookie_name, path="/")
    return AuthStatusResponse(
        auth_enabled=settings.auth_enabled,
        authenticated=not settings.auth_enabled,
        configured=(not settings.auth_enabled) or settings.has_valid_auth_config(),
    )
