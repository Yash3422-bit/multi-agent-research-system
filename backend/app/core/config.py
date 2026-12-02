"""Environment-driven application configuration."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_PATH = PROJECT_ROOT / ".env"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_PLACEHOLDER_TAVILY_KEYS = {
    "",
    "your_tavily_api_key_here",
    "your_tavily_api_key",
    "your_secret_value",
}

_PLACEHOLDER_ACCESS_KEYS = {
    "",
    "change_me",
    "your_access_key_here",
    "replace_with_strong_passcode",
    "change_me_strong_access_key",
}


def _parse_int(raw: str | None, default: int) -> int:
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _parse_float(raw: str | None, default: float) -> float:
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Validated backend runtime configuration (secrets hidden from repr)."""

    app_name: str = "Multi-Agent Research Platform"
    app_version: str = "0.3.0"
    api_v1_prefix: str = "/api/v1"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    tavily_api_key: str = field(default="", repr=False)
    database_url: str = field(
        default=f"sqlite:///{(PROJECT_ROOT / 'research_platform.db').as_posix()}",
        repr=False,
    )
    frontend_url: str = "http://localhost:5173"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    request_timeout_seconds: int = 600
    max_request_body_bytes: int = 65536
    rate_limit_requests: int = 240
    rate_limit_window_seconds: int = 60
    run_embedded_worker: bool = True
    max_concurrent_jobs: int = 1
    worker_poll_interval_seconds: float = 0.5
    langsmith_tracing: bool = False
    langsmith_api_key: str = field(default="", repr=False)
    auth_enabled: bool = False
    auth_access_key: str = field(default="", repr=False)
    auth_session_secret: str = field(default="", repr=False)
    auth_session_ttl_seconds: int = 86400
    auth_cookie_secure: bool = False
    auth_cookie_name: str = "research_session"

    def has_tavily_key(self) -> bool:
        """Return True when a non-placeholder Tavily key is configured."""
        return self.tavily_api_key.strip() not in _PLACEHOLDER_TAVILY_KEYS

    def has_valid_auth_config(self) -> bool:
        """Return True when authentication is configured with a non-placeholder access key."""
        cleaned = self.auth_access_key.strip()
        return cleaned not in _PLACEHOLDER_ACCESS_KEYS and len(cleaned) >= 8

    @property
    def cors_origins(self) -> list[str]:
        """Return allowed CORS origins parsed from FRONTEND_URL."""
        return [origin.strip() for origin in self.frontend_url.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load and cache Settings from the repository .env file and environment."""
    if DEFAULT_ENV_PATH.exists():
        load_dotenv(dotenv_path=DEFAULT_ENV_PATH, override=False)

    default_sqlite = f"sqlite:///{(PROJECT_ROOT / 'research_platform.db').as_posix()}"
    return Settings(
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip(),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip(),
        tavily_api_key=os.getenv("TAVILY_API_KEY", "").strip(),
        database_url=os.getenv("DATABASE_URL", default_sqlite).strip() or default_sqlite,
        frontend_url=os.getenv("FRONTEND_URL", "http://localhost:5173").strip(),
        api_host=os.getenv("API_HOST", "0.0.0.0").strip(),
        api_port=_parse_int(os.getenv("API_PORT"), 8000),
        request_timeout_seconds=_parse_int(os.getenv("REQUEST_TIMEOUT_SECONDS"), 600),
        max_request_body_bytes=_parse_int(os.getenv("MAX_REQUEST_BODY_BYTES"), 65536),
        rate_limit_requests=_parse_int(os.getenv("RATE_LIMIT_REQUESTS"), 240),
        rate_limit_window_seconds=_parse_int(os.getenv("RATE_LIMIT_WINDOW_SECONDS"), 60),
        run_embedded_worker=_parse_bool(os.getenv("RUN_EMBEDDED_WORKER"), True),
        max_concurrent_jobs=max(1, _parse_int(os.getenv("MAX_CONCURRENT_JOBS"), 1)),
        worker_poll_interval_seconds=max(
            0.05, _parse_float(os.getenv("WORKER_POLL_INTERVAL_SECONDS"), 0.5)
        ),
        langsmith_tracing=_parse_bool(os.getenv("LANGSMITH_TRACING"), False),
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY", "").strip(),
        auth_enabled=_parse_bool(os.getenv("AUTH_ENABLED"), False),
        auth_access_key=os.getenv("APP_ACCESS_KEY", "").strip(),
        auth_session_secret=os.getenv("APP_AUTH_SECRET", "").strip(),
        auth_session_ttl_seconds=max(
            60, _parse_int(os.getenv("APP_AUTH_TTL_SECONDS"), 86400)
        ),
        auth_cookie_secure=_parse_bool(os.getenv("APP_AUTH_COOKIE_SECURE"), False),
        auth_cookie_name=(
            os.getenv("APP_AUTH_COOKIE_NAME", "research_session").strip()
            or "research_session"
        ),
    )
