"""FastAPI backend tests (health, readiness, validation, security, and queued research)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.schemas.research import DependencyStatus


def _test_settings(tmp_path: Path, **overrides) -> Settings:
    db_path = (tmp_path / "api_test.db").as_posix()
    defaults = {
        "tavily_api_key": "tvly-test-secret-never-leak",
        "ollama_base_url": "http://localhost:11434",
        "ollama_model": "qwen2.5:3b",
        "database_url": f"sqlite:///{db_path}",
        "frontend_url": "http://localhost:5173",
        "rate_limit_requests": 50,
        "rate_limit_window_seconds": 60,
        "max_request_body_bytes": 4096,
        "run_embedded_worker": False,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_health_endpoint_and_security_headers(tmp_path):
    app = create_app(_test_settings(tmp_path), start_worker=False)
    with TestClient(app) as client:
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        assert root_resp.json()["health"] == "/api/v1/health"

        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"


def test_readiness_endpoint_ready_and_degraded(tmp_path):
    app_ok = create_app(_test_settings(tmp_path), start_worker=False)
    with TestClient(app_ok) as client_ok:
        with patch(
            "backend.app.services.health_service.check_ollama",
            return_value=(
                DependencyStatus(status="ok", detail="Ollama service reachable."),
                DependencyStatus(status="ok", detail="Model 'qwen2.5:3b' is available."),
            ),
        ):
            resp_ok = client_ok.get("/api/v1/ready")

        assert resp_ok.status_code == 200
        body_ok = resp_ok.json()
        assert body_ok["status"] == "ready"
        assert body_ok["checks"]["database"]["status"] == "ok"
        assert "tvly-test-secret-never-leak" not in resp_ok.text

    app_bad = create_app(_test_settings(tmp_path, tavily_api_key=""), start_worker=False)
    with TestClient(app_bad) as client_bad:
        with patch(
            "backend.app.services.health_service.check_ollama",
            return_value=(
                DependencyStatus(status="unavailable", detail="Ollama service is not reachable."),
                DependencyStatus(status="unavailable", detail="Cannot verify model."),
            ),
        ):
            resp_bad = client_bad.get("/api/v1/ready")

        assert resp_bad.status_code == 503
        assert resp_bad.json()["status"] == "degraded"
        assert resp_bad.json()["checks"]["tavily"]["status"] == "unconfigured"


def test_research_request_validation_and_size_limit(tmp_path):
    app = create_app(_test_settings(tmp_path, max_request_body_bytes=300), start_worker=False)
    with TestClient(app) as client:
        resp_short = client.post("/api/v1/research", json={"research_question": "hi"})
        assert resp_short.status_code == 422
        assert resp_short.json()["error"] == "validation_error"

        resp_depth = client.post(
            "/api/v1/research",
            json={"research_question": "Valid research question?", "research_depth": "invalid"},
        )
        assert resp_depth.status_code == 422

        oversized = {"research_question": "Valid question?", "research_context": "x" * 500}
        resp_big = client.post("/api/v1/research", json=oversized)
        assert resp_big.status_code == 413


def test_rate_limiting(tmp_path):
    app = create_app(
        _test_settings(tmp_path, rate_limit_requests=2, rate_limit_window_seconds=60),
        start_worker=False,
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/health").status_code == 200
        resp_limited = client.get("/api/v1/health")
        assert resp_limited.status_code == 429
        assert resp_limited.json()["error"] == "rate_limit_exceeded"


def test_submit_research_runs_via_worker_without_leaking_secrets(tmp_path):
    app = create_app(_test_settings(tmp_path), start_worker=False)

    fake_tavily = MagicMock()
    fake_tavily.invoke.return_value = {
        "results": [
            {
                "title": "Renewable Energy Grid Integration",
                "url": "https://nist.gov/renewable-grid",
                "content": "Grid-scale battery storage improves renewable energy reliability.",
            }
        ]
    }
    fake_researcher_llm = MagicMock()
    fake_researcher_llm.invoke.return_value = SimpleNamespace(
        content="Battery storage supports renewable grid stability [1]."
    )
    fake_analyst_llm = MagicMock()
    fake_analyst_llm.invoke.side_effect = [
        SimpleNamespace(
            content=(
                "ANALYSIS:\nBattery storage improves grid reliability [1].\n\n"
                "KEY INSIGHTS:\n- Storage reduces curtailment [1].\n\n"
                "EVIDENCE GAPS:\n- Regional cost comparisons remain limited.\n"
            )
        ),
        SimpleNamespace(content='{"results": ['
            '{"claim_id": 1, "verdict": "supported", "reason": "Evidence supports the claim."},'
            '{"claim_id": 2, "verdict": "supported", "reason": "Evidence supports the claim."}'
            ']}'),
    ]

    fake_writer_file = tmp_path / "agents" / "writer.py"
    fake_writer_file.parent.mkdir(parents=True, exist_ok=True)
    fake_writer_file.write_text("", encoding="utf-8")

    with TestClient(app) as client:
        create_resp = client.post(
            "/api/v1/research",
            json={
                "research_question": "How does battery storage support renewable energy?",
                "research_depth": "basic",
                "max_sources": 5,
            },
        )
        assert create_resp.status_code == 202
        created = create_resp.json()
        assert created["status"] == "pending"
        rid = created["research_id"]

        with patch("agents.researcher.TavilySearch", return_value=fake_tavily):
            with patch("agents.researcher.ChatOllama", return_value=fake_researcher_llm):
                with patch("agents.analyst.ChatOllama", return_value=fake_analyst_llm):
                    with patch("agents.writer.__file__", str(fake_writer_file)):
                        ran = app.state.research_worker.run_once()
        assert ran is True

        detail = client.get(f"/api/v1/research/{rid}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["status"] == "completed"
        assert body["source_count"] == 1
        assert body["sources"][0]["source_type"] == "official_documentation"
        assert "## 8. References" in body["final_report"]
        assert "tvly-test-secret-never-leak" not in detail.text


def test_auth_fail_closed_when_misconfigured(tmp_path):
    app = create_app(
        _test_settings(tmp_path, auth_enabled=True, auth_access_key="short"),
        start_worker=False,
    )
    with TestClient(app) as client:
        status_resp = client.get("/api/v1/auth/status")
        assert status_resp.status_code == 200
        assert status_resp.json() == {
            "auth_enabled": True,
            "authenticated": False,
            "configured": False,
        }

        stats_resp = client.get("/api/v1/dashboard/stats")
        assert stats_resp.status_code == 503

        login_resp = client.post("/api/v1/auth/login", json={"access_key": "short"})
        assert login_resp.status_code == 503


def test_auth_cookie_session_bearer_and_logout(tmp_path):
    app = create_app(
        _test_settings(
            tmp_path,
            auth_enabled=True,
            auth_access_key="super-strong-passcode-123",
            auth_session_secret="signing-secret-xyz",
        ),
        start_worker=False,
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/dashboard/stats").status_code == 401
        assert client.get("/api/v1/research").status_code == 401

        bad_login = client.post("/api/v1/auth/login", json={"access_key": "wrong-passcode"})
        assert bad_login.status_code == 401

        good_login = client.post(
            "/api/v1/auth/login",
            json={"access_key": "super-strong-passcode-123"},
        )
        assert good_login.status_code == 200
        assert good_login.json()["authenticated"] is True
        assert "research_session" in client.cookies

        assert client.get("/api/v1/dashboard/stats").status_code == 200
        assert client.get("/api/v1/research").status_code == 200

        logout_resp = client.post("/api/v1/auth/logout")
        assert logout_resp.status_code == 200
        assert logout_resp.json()["authenticated"] is False
        assert client.get("/api/v1/dashboard/stats").status_code == 401

        bearer_resp = client.get(
            "/api/v1/dashboard/stats",
            headers={"Authorization": "Bearer super-strong-passcode-123"},
        )
        assert bearer_resp.status_code == 200


def test_auth_login_throttles_repeated_failures(tmp_path):
    app = create_app(
        _test_settings(
            tmp_path,
            auth_enabled=True,
            auth_access_key="super-strong-passcode-123",
            auth_session_secret="signing-secret-xyz",
        ),
        start_worker=False,
    )
    with TestClient(app) as client:
        for _ in range(10):
            resp = client.post("/api/v1/auth/login", json={"access_key": "wrong-pass"})
            assert resp.status_code == 401
        blocked = client.post("/api/v1/auth/login", json={"access_key": "super-strong-passcode-123"})
        assert blocked.status_code == 429
