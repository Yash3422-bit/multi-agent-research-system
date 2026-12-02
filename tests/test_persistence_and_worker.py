"""Tests for Alembic migrations, DB persistence, background worker, SSE, and cancellation."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


def _settings_for(db_path: Path, **overrides) -> Settings:
    defaults = {
        "tavily_api_key": "tvly-secret-do-not-expose",
        "ollama_base_url": "http://localhost:11434",
        "ollama_model": "qwen2.5:3b",
        "database_url": f"sqlite:///{db_path.as_posix()}",
        "frontend_url": "http://localhost:5173",
        "rate_limit_requests": 100,
        "rate_limit_window_seconds": 60,
        "run_embedded_worker": False,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_alembic_upgrade_and_downgrade(tmp_path):
    db_path = tmp_path / "alembic_test.db"
    alembic_cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")

    command.upgrade(alembic_cfg, "head")
    assert db_path.exists()
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")


def test_full_persistence_endpoints_sse_and_restart_survival(tmp_path):
    db_path = tmp_path / "persistent.db"
    fake_writer_file = tmp_path / "agents" / "writer.py"
    fake_writer_file.parent.mkdir(parents=True, exist_ok=True)
    fake_writer_file.write_text("", encoding="utf-8")

    fake_tavily = MagicMock()
    fake_tavily.invoke.return_value = {
        "results": [
            {
                "title": "LangGraph Agents Paper",
                "url": "https://arxiv.org/abs/2601.5555",
                "content": "Multi-agent workflows coordinate planning and execution.",
            },
            {
                "title": "Engineering Blog",
                "url": "https://engineering.example.com/blog/agents",
                "content": "Multi-agent workflows improve modularity.",
            },
        ]
    }
    fake_researcher_llm = MagicMock()
    fake_researcher_llm.invoke.return_value = SimpleNamespace(
        content="Multi-agent workflows coordinate tasks [https://arxiv.org/abs/2601.5555]."
    )
    fake_analyst_llm = MagicMock()
    fake_analyst_llm.invoke.side_effect = [
        SimpleNamespace(
            content=(
                "ANALYSIS:\nMulti-agent designs separate responsibilities [1][2].\n\n"
                "KEY INSIGHTS:\n- Modular roles simplify debugging [1].\n\n"
                "EVIDENCE GAPS:\n- Long-horizon reliability benchmarks remain sparse.\n"
            )
        ),
        SimpleNamespace(content='{"results": ['
            '{"claim_id": 1, "verdict": "supported", "reason": "Evidence supports the claim."},'
            '{"claim_id": 2, "verdict": "supported", "reason": "Evidence supports the claim."},'
            '{"claim_id": 3, "verdict": "supported", "reason": "Evidence supports the claim."}'
            ']}'),
    ]

    app1 = create_app(_settings_for(db_path), start_worker=False)
    with TestClient(app1) as client1:
        create_resp = client1.post(
            "/api/v1/research",
            json={"research_question": "How do multi-agent workflows coordinate tasks?"},
        )
        assert create_resp.status_code == 202
        rid = create_resp.json()["research_id"]

        status_before = client1.get(f"/api/v1/research/{rid}/status")
        assert status_before.status_code == 200
        assert status_before.json()["status"] == "pending"

        with patch("agents.researcher.TavilySearch", return_value=fake_tavily):
            with patch("agents.researcher.ChatOllama", return_value=fake_researcher_llm):
                with patch("agents.analyst.ChatOllama", return_value=fake_analyst_llm):
                    with patch("agents.writer.__file__", str(fake_writer_file)):
                        assert app1.state.research_worker.run_once() is True

        # Verify SSE stream emits persisted lifecycle events cleanly
        sse_resp = client1.get(f"/api/v1/research/{rid}/events")
        assert sse_resp.status_code == 200
        event_names = [
            line.split(": ", 1)[1]
            for line in sse_resp.text.splitlines()
            if line.startswith("event: ")
        ]
        assert event_names == [
            "connected",
            "job_queued",
            "workflow_started",
            "agent_started",
            "agent_completed",
            "agent_started",
            "agent_completed",
            "agent_started",
            "agent_completed",
            "workflow_completed",
        ]
        data_frames = [
            json.loads(line[6:])
            for line in sse_resp.text.splitlines()
            if line.startswith("data: ")
        ]
        assert data_frames[0]["research_id"] == rid
        assert all(frame.get("research_id") == rid for frame in data_frames)
        assert all("created_at" in frame for frame in data_frames[1:])

        # Reconnection via Last-Event-ID replays only newer events
        reconnect_resp = client1.get(
            f"/api/v1/research/{rid}/events",
            headers={"Last-Event-ID": "7"},
        )
        reconnect_ids = [
            line.split(": ", 1)[1]
            for line in reconnect_resp.text.splitlines()
            if line.startswith("id: ")
        ]
        assert reconnect_ids == ["8", "9"]

        # Verify sources filter, analysis, report, download, and dashboard stats
        all_sources = client1.get(f"/api/v1/research/{rid}/sources")
        assert all_sources.status_code == 200
        assert all_sources.json()["total"] == 2

        academic_only = client1.get(
            f"/api/v1/research/{rid}/sources",
            params={"source_type": "academic_or_research"},
        )
        assert academic_only.json()["total"] == 1

        analysis_resp = client1.get(f"/api/v1/research/{rid}/analysis")
        assert analysis_resp.status_code == 200
        assert len(analysis_resp.json()["key_insights"]) == 1
        assert len(analysis_resp.json()["evidence_gaps"]) == 1
        assert len(analysis_resp.json()["supporting_references"]) == 2

        report_resp = client1.get(f"/api/v1/research/{rid}/report")
        assert report_resp.status_code == 200
        assert "## 1. Executive Summary" in report_resp.json()["final_report"]

        dl_resp = client1.get(f"/api/v1/research/{rid}/report/download")
        assert dl_resp.status_code == 200
        assert "attachment; filename=" in dl_resp.headers["content-disposition"]

        stats_resp = client1.get("/api/v1/dashboard/stats")
        assert stats_resp.status_code == 200
        stats = stats_resp.json()
        assert stats["total_projects"] == 1
        assert stats["completed_projects"] == 1
        assert stats["total_sources_collected"] == 2
        assert stats["reports_generated"] == 1

    # Simulate full server restart against the same DB file
    app2 = create_app(_settings_for(db_path), start_worker=False)
    with TestClient(app2) as client2:
        persisted = client2.get(f"/api/v1/research/{rid}")
        assert persisted.status_code == 200
        assert persisted.json()["status"] == "completed"

        filtered = client2.get(
            "/api/v1/research",
            params={"search": "coordinate", "status": "completed", "sort": "newest"},
        )
        assert filtered.status_code == 200
        assert filtered.json()["total"] == 1

        deleted = client2.delete(f"/api/v1/research/{rid}")
        assert deleted.status_code == 204
        assert client2.get(f"/api/v1/research/{rid}").status_code == 404


def test_cancel_pending_and_running_job_plus_crash_recovery(tmp_path):
    db_path = tmp_path / "cancel.db"
    app = create_app(_settings_for(db_path), start_worker=False)

    with TestClient(app) as client:
        # 1. Cancel pending job before worker runs
        r1 = client.post("/api/v1/research", json={"research_question": "Cancel while pending?"})
        rid1 = r1.json()["research_id"]
        c1 = client.post(f"/api/v1/research/{rid1}/cancel")
        assert c1.status_code == 200
        assert c1.json()["status"] == "cancelled"
        assert app.state.research_worker.run_once() is False

        # 2. Cancel running job right after researcher finishes
        r2 = client.post("/api/v1/research", json={"research_question": "Cancel mid workflow?"})
        rid2 = r2.json()["research_id"]

        def _fake_stream(_state, config=None, stream_mode="updates"):
            yield {
                "researcher": {
                    "sources": [
                        {
                            "title": "Doc",
                            "url": "https://arxiv.org/abs/2601.0001",
                            "content": "Snippet",
                            "source_type": "academic_or_research",
                            "source_quality": "potentially_reliable",
                        }
                    ],
                    "research_findings": ["Finding 1"],
                    "errors": [],
                }
            }
            # Simulate user calling POST /cancel while researcher finished
            app.state.research_repository.request_cancellation(rid2)
            yield {"analyst": {"analysis": "A", "key_insights": ["I"], "evidence_gaps": ["G"]}}

        fake_graph = MagicMock()
        fake_graph.stream.side_effect = _fake_stream

        with patch("backend.app.services.worker.build_research_graph", return_value=fake_graph):
            assert app.state.research_worker.run_once() is True

        status_after = client.get(f"/api/v1/research/{rid2}/status").json()
        assert status_after["status"] == "cancelled"
        events_text = client.get(f"/api/v1/research/{rid2}/events").text
        last_line = [l for l in events_text.splitlines() if l.startswith("data: ")][-1]
        assert json.loads(last_line[6:])["event_type"] == "workflow_cancelled"

        # 3. Orphaned running job recovery on startup
        r3 = client.post("/api/v1/research", json={"research_question": "Simulate crash recovery?"})
        rid3 = r3.json()["research_id"]
        claimed = app.state.research_repository.claim_next_pending_job()
        assert claimed is not None and claimed["project_id"] == rid3
        recovered = app.state.research_repository.recover_orphaned_running_jobs()
        assert recovered == 1
        assert client.get(f"/api/v1/research/{rid3}/status").json()["status"] == "failed"
