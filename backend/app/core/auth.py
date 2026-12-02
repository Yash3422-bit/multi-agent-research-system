"""Session cookie and bearer token authentication helpers."""

from __future__ import annotations

import base64
from collections import defaultdict, deque
import hashlib
import hmac
import json
import secrets
import threading
import time

from fastapi import HTTPException, Request, status

from backend.app.core.config import Settings


def resolve_signing_key(settings: Settings) -> bytes:
    """Derive a 32-byte HMAC signing key without ever falling back to a hardcoded static key."""
    configured_secret = settings.auth_session_secret.strip()
    if configured_secret:
        return hashlib.sha256(configured_secret.encode("utf-8")).digest()
    return secrets.token_bytes(32)


def verify_access_key(provided: str, expected: str) -> bool:
    """Constant-time verification of provided passcode / bearer key."""
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def create_session_token(signing_key: bytes, ttl_seconds: int) -> str:
    """Mint a signed session token with expiration timestamp."""
    payload = {
        "exp": int(time.time()) + max(60, ttl_seconds),
        "nonce": secrets.token_hex(8),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(signing_key, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str, signing_key: bytes) -> bool:
    """Verify HMAC signature and expiration on a session token."""
    if not token or "." not in token:
        return False
    b64, sig = token.rsplit(".", 1)
    expected_sig = hmac.new(signing_key, b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return False
    try:
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        exp = int(payload.get("exp", 0))
    except Exception:
        return False
    return exp > int(time.time())


def _extract_bearer_token(request: Request) -> str:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return ""


def is_request_authenticated(request: Request) -> bool:
    """Return True when the current request carries a valid session cookie or Bearer token."""
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled:
        return True
    if not settings.has_valid_auth_config():
        return False

    cookie_token = request.cookies.get(settings.auth_cookie_name, "")
    signing_key: bytes = request.app.state.auth_signing_key
    if verify_session_token(cookie_token, signing_key):
        return True

    bearer = _extract_bearer_token(request)
    return verify_access_key(bearer, settings.auth_access_key)


async def require_authenticated(request: Request) -> None:
    """FastAPI router dependency enforcing authentication when AUTH_ENABLED=true."""
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled:
        return

    if not settings.has_valid_auth_config():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is enabled but APP_ACCESS_KEY is missing or insecure.",
        )

    if not is_request_authenticated(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )


class LoginFailureTracker:
    """In-memory per-IP sliding-window throttle for failed login attempts."""

    def __init__(self, *, max_failures: int = 10, window_seconds: int = 60) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, bucket: deque[float], now: float) -> None:
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def is_blocked(self, client_key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            bucket = self._failures[client_key]
            self._prune(bucket, now)
            return len(bucket) >= self.max_failures

    def record_failure(self, client_key: str) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._failures[client_key]
            self._prune(bucket, now)
            bucket.append(now)

    def clear(self, client_key: str) -> None:
        with self._lock:
            self._failures.pop(client_key, None)
