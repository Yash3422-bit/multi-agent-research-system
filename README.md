# Multi-Agent Research System

An evidence-grounded, full-stack multi-agent AI research platform powered by **LangGraph**, **FastAPI**, **Ollama**, **Tavily**, **SQLAlchemy / Alembic**, and **React + TypeScript + Vite**.

---

## 1. Project Overview

The Multi-Agent Research System automates topic investigation by coordinating three specialized AI agents—**Researcher → Analyst → Writer**—behind an asynchronous job queue, persisted database storage, and live Server-Sent Events (SSE) progress streaming. Users can launch research questions from either the web workspace or the preserved CLI (`main.py`), monitor live execution, inspect classified web sources, review key insights and evidence gaps, and download citation-verified Markdown reports.

---

## 2. Problem Statement

Ad-hoc LLM chat responses frequently hallucinate citations, conflate unverified blogs with primary sources, and lack reproducible audit trails. Single-prompt wrappers also block the UI during long-running multi-step web retrieval and synthesis.

This platform addresses those issues by separating retrieval, critical synthesis, and report formatting into explicit stateful LangGraph stages with numbered `[N]` citation tracking, persistent execution logs, cooperative cancellation, and downloadable audit-ready Markdown outputs.

---

## 3. Key Features

- **Three-Stage LangGraph Pipeline:** Sequential execution across Researcher, Analyst, and Writer nodes with shared typed `ResearchState`.
- **Source Deduplication & Heuristic Classification:** Deduplicates web/arXiv results and attaches transparent heuristic domain labels (`source_type`, `source_quality`) with UI disclaimers reminding users that labels are heuristics, not peer review.
- **Source Quality Scoring:** Calculates a transparent 0–100 heuristic score using relevance (40%), credibility (30%), and evidence completeness (30%), with `high` (75–100), `medium` (50–74), and `low` (0–49) labels. Scores are prioritization hints, not proof of factual accuracy, trustworthiness, or peer review.
- **Two-Layer Citation Verification:** Analyst independently evaluates cited claims against available source excerpts using `supported`, `unsupported`, or `uncertain` verdicts, with a bounded limit of 20 claim/source pairs. Writer separately validates final report citation numbers and reports `valid_citations`, `invalid_citations`, and `unused_references`. Verification warnings are preserved across the workflow; LLM-based semantic checks are not a guarantee of factual correctness.
- **Live SSE Streaming & Reconnect Replay:** Streams persisted workflow events (`job_queued`, `workflow_started`, `agent_started`, `agent_completed`, `workflow_completed`, `workflow_failed`, `workflow_cancelled`) with `Last-Event-ID` / `after_seq` catch-up and keepalives.
- **Database Persistence & Job Recovery:** Backed by PostgreSQL (Docker Compose default) or SQLite (local development) with Alembic migrations and orphan-job crash recovery.
- **Multi-Page React Workspace:** Dashboard statistics & charts, validated New Research launcher, Live Workflow monitor, filterable Sources explorer, Markdown-rendered Analysis & Insights, formatted Report Viewer with export/copy/print, and searchable Research History.
- **CLI Backward Compatibility:** Preserves standalone execution via `python main.py`.

---

## 4. Architecture Diagram

```mermaid
flowchart TB
    Browser["Browser Client (React SPA :8080 / :5173)"]

    subgraph Docker_Network["Container Network (Production Compose)"]
        Nginx["Frontend Container<br/>nginxinc/nginx-unprivileged:1.27-alpine (:8080)<br/>SPA Routing + /api/ + Unbuffered SSE Proxy"]
        FastAPI["Backend Container<br/>Python 3.12 + FastAPI + Uvicorn (:8000)<br/>Embedded ResearchWorker + Security Middleware"]
        Postgres[("PostgreSQL 16<br/>postgres_data volume")]
    end

    Ollama["Host Ollama Service (:11434)<br/>via host.docker.internal (or --profile ollama)"]
    Tavily["Tavily Web Search API (HTTPS)"]
    Outputs[("Persistent Markdown Reports<br/>./outputs/research_report_*.md")]

    Browser -->|HTTP / EventSource SSE| Nginx
    Nginx -->|"/api/* proxy"| FastAPI
    FastAPI -->|SQLAlchemy / Alembic| Postgres
    FastAPI -->|LangGraph ResearchWorker| Ollama
    FastAPI -->|TavilySearch| Tavily
    FastAPI -->|Write .md files| Outputs
```

---

## 5. Agent Workflow Explanation

```mermaid
flowchart LR
    Q["User Query & Constraints"] --> R["1. Researcher Agent<br/>(agents/researcher.py)"]
    R -->|"Deduplicated sources +<br/>heuristic labels + findings"| A["2. Analyst Agent<br/>(agents/analyst.py)"]
    A -->|"Evidence-grounded analysis +<br/>key insights + evidence gaps"| W["3. Writer Agent<br/>(agents/writer.py)"]
    W -->|"8-section Markdown report +<br/>citation validation + outputs/*.md"| DB["Persisted Research Record"]
```

1. **Researcher Agent (`agents/researcher.py`):** Expands the question into focused search queries, queries Tavily, deduplicates URL/arXiv/title entries, assigns heuristic domain quality/type labels, and uses Ollama (`OLLAMA_MODEL`, default `qwen2.5:3b`) to synthesize cited findings.
2. **Analyst Agent (`agents/analyst.py`):** Receives formatted source excerpts preserving exact `[N]` numbering, synthesizes evidence-based findings via Ollama, extracts `key_insights`, and explicitly captures `evidence_gaps`.
3. **Writer Agent (`agents/writer.py`):** Builds an 8-section Markdown report (`Executive Summary`, `Research Question and Scope`, `Research Findings`, `Detailed Analysis`, `Key Insights`, `Evidence Gaps and Limitations`, `Conclusion`, `References`), validates citations against source bounds, and writes `outputs/research_report_<timestamp>.md`.

---

## 6. Technology Stack

| Layer | Technologies |
|---|---|
| **Backend & AI Orchestration** | Python `3.12`, FastAPI `0.165.0`, Uvicorn `0.55.0`, Pydantic `2.14.4`, LangGraph `1.2.24`, LangChain `1.5.2`, `langchain-ollama`, `langchain-tavily` |
| **LLM & Search** | Local Ollama (`qwen2.5:3b`), Tavily Web Search API |
| **Persistence & Migrations** | SQLAlchemy `2.1.9`, Alembic `1.20.1`, `psycopg[binary]` `3.3.9` (PostgreSQL 16), SQLite fallback |
| **Frontend** | React `19.1`, TypeScript `5.8`, Vite `6.3`, Tailwind CSS `v4`, TanStack Query, React Router, Recharts, `react-markdown`, `remark-gfm`, `rehype-sanitize`, `rehype-highlight`, Zod |
| **DevOps & Testing** | Docker, Docker Compose, unprivileged Nginx `1.27-alpine`, GitHub Actions CI, Pytest, Vitest, Testing Library, Playwright |

---

## 7. Repository Structure

```text
Multi-Agent Research System/
├── agents/                     # Researcher, Analyst, and Writer LangGraph nodes
├── backend/
│   ├── alembic/                # Alembic migration scripts (0001_initial_schema)
│   ├── app/
│   │   ├── api/v1/             # REST + SSE routers (health, research, dashboard)
│   │   ├── core/               # Settings, DB engine, logging config
│   │   ├── middleware/         # Security headers, rate limit, body limit, error handlers
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── repositories/       # Persistence and event stream queries
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   └── services/           # Health checks, research service, ResearchWorker
│   └── Dockerfile              # Non-root UID 1000 Python 3.12 backend container
├── frontend/
│   ├── e2e/                    # Playwright Chromium E2E test suite
│   ├── src/
│   │   ├── components/         # Layout shell, status badges, shared UI components
│   │   ├── contexts/           # ThemeContext (persisted dark/light toggle)
│   │   ├── hooks/              # useResearchStream (EventSource SSE + reconnect)
│   │   ├── pages/              # Dashboard, NewResearch, LiveWorkflow, Sources, Analysis, Report, History
│   │   └── services/           # Typed fetch API client (defaults to /api/v1)
│   ├── Dockerfile              # Multi-stage Node 22 -> unprivileged Nginx (:8080)
│   └── nginx.conf              # SPA routing + /api/ & unbuffered SSE reverse proxy
├── graph/                      # ResearchState definition and LangGraph builder
├── tools/                      # Web search helper utilities
├── tests/                      # Backend pytest test suite (API, worker, persistence, compat)
├── outputs/                    # Generated Markdown research reports (persisted)
├── .github/workflows/ci.yml    # GitHub Actions CI pipeline
├── .env.example                # Documented environment variable template
├── alembic.ini                 # Alembic CLI configuration
├── docker-compose.yml          # Production stack (Postgres + Backend + Frontend + optional Ollama)
├── docker-compose.dev.yml      # Hot-reload Compose development overlay
└── main.py                     # Standalone CLI research runner
```

---

## 8. Prerequisites

- **Local Development:**
  - Python `3.12+`
  - Node.js `22+` and `npm`
  - [Ollama](https://ollama.com) installed locally
  - A [Tavily API key](https://app.tavily.com)
- **Container Deployment:**
  - Docker Engine / Docker Desktop with Compose v2 (`docker compose`)
  - Host Ollama running (or use `--profile ollama` in Compose)

---

## 9. Local Development Setup

### Windows PowerShell

```powershell
Set-Location "C:\Users\Yash Mehta\Multi-Agent Research System"
Copy-Item .env.example .env
# Edit `.env` to add your TAVILY_API_KEY and POSTGRES_PASSWORD

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### Frontend Dependencies

```powershell
Set-Location "C:\Users\Yash Mehta\Multi-Agent Research System\frontend"
npm ci
```

---

## 10. Ollama Installation & Model Setup

1. Install Ollama from [https://ollama.com](https://ollama.com) and start the service.
2. Pull the default model:
   ```powershell
   ollama pull qwen2.5:3b
   ```
3. Verify the local API responds:
   ```powershell
   Invoke-RestMethod http://127.0.0.1:11434/api/tags
   ```
4. **Docker-to-Host Note:** In `docker-compose.yml`, the backend container reaches host Ollama at `http://host.docker.internal:11434` (`extra_hosts: ["host.docker.internal:host-gateway"]`). If Ollama on your host only listens on loopback and containers report connection refused, set `OLLAMA_HOST=0.0.0.0:11434` on the host before starting Ollama.

---

## 11. Tavily Configuration

1. Create an API key at [https://app.tavily.com](https://app.tavily.com).
2. Set `TAVILY_API_KEY` inside your untracked `.env` file (never commit `.env` or embed keys into Docker images).
3. Verify configuration readiness without exposing secret values via `GET /api/v1/ready` (`checks.tavily.status == "ok"`).

---

## 12. Environment Variable Reference

| Variable | Default (`.env.example`) | Description |
|---|---|---|
| `TAVILY_API_KEY` | `your_tavily_api_key_here` | **Required.** Tavily search key. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama base URL for host Python runs. |
| `CONTAINER_OLLAMA_BASE_URL` | `http://host.docker.internal:11434` | Ollama URL override inside Docker Compose (`http://ollama:11434` for `--profile ollama`). |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Ollama model used by Researcher and Analyst agents (`llama3.2:1b` or `qwen2.5:1.5b` run ~2–3x faster on CPU). |
| `OLLAMA_KEEP_ALIVE` | `15m` | Keeps the loaded Ollama model warm in memory across pipeline steps. |
| `ENABLE_SEMANTIC_VERIFICATION` | `auto` | Controls 2nd Analyst LLM verification pass (`auto` skips in `basic` depth and runs in `advanced`; accepts `true`/`false`). |
| `DATABASE_URL` | `sqlite:///./research_platform.db` | Local SQLAlchemy URL (SQLite fallback for host dev). |
| `POSTGRES_USER` | `postgres` | PostgreSQL username for Compose. |
| `POSTGRES_PASSWORD` | *Required for Compose* | PostgreSQL password; required via `${POSTGRES_PASSWORD:?...}` in `docker-compose.yml`. |
| `POSTGRES_DB` | `research_platform` | PostgreSQL database name for Compose. |
| `CONTAINER_DATABASE_URL` | *Constructed from `POSTGRES_*`* | Optional full container DB URL override. |
| `FRONTEND_PORT` | `8080` | Host HTTP port published by Nginx frontend in `docker-compose.yml`. |
| `BACKEND_PORT` | `8000` | Host port published by the backend in the development Compose override; maps to container port `8000`. |
| `FRONTEND_URL` | `http://localhost:5173` | Allowed CORS origins for direct backend access. |
| `CONTAINER_FRONTEND_URL` | `http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173` | CORS origin override inside Docker Compose. |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` | FastAPI listen address and internal port. |
| `REQUEST_TIMEOUT_SECONDS` | `600` | Request timeout budget (aligned with CPU Ollama execution times). |
| `MAX_REQUEST_BODY_BYTES` | `65536` | Maximum request payload limit (`413` when exceeded). |
| `RATE_LIMIT_REQUESTS` | `240` | Max API requests per client IP per `RATE_LIMIT_WINDOW_SECONDS` (`60s`). |
| `RUN_EMBEDDED_WORKER` | `true` | Enables embedded `ResearchWorker` inside FastAPI lifespan. |
| `MAX_CONCURRENT_JOBS` | `1` | Worker concurrency limit. |
| `WORKER_POLL_INTERVAL_SECONDS` | `0.5` | Database queue polling interval. |
| `AUTH_ENABLED` | `false` | Enables workspace access-key authentication across API, SSE, and UI. |
| `APP_ACCESS_KEY` | empty | Shared workspace passcode / Bearer key (`>= 8` chars required when `AUTH_ENABLED=true`). |
| `APP_AUTH_SECRET` | empty | HMAC signing secret for persistent session cookies across backend restarts. |
| `APP_AUTH_TTL_SECONDS` | `86400` | Signed session cookie lifetime in seconds (`24h` default). |
| `APP_AUTH_COOKIE_SECURE` | `false` | Sets `Secure` attribute on session cookies (enable behind HTTPS). |
| `LANGSMITH_TRACING` / `LANGSMITH_API_KEY` | `false` / empty | Optional LangSmith tracing integration. |

---

## 13. Backend Startup

```powershell
Set-Location "C:\Users\Yash Mehta\Multi-Agent Research System"
.\.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or run the preserved standalone CLI workflow directly:

```powershell
.\.venv\Scripts\python.exe main.py
```

---

## 14. Frontend Startup

```powershell
Set-Location "C:\Users\Yash Mehta\Multi-Agent Research System\frontend"
npm run dev
```

Vite serves the app at `http://localhost:5173` and proxies `/api/*` requests to `http://127.0.0.1:8000` (configurable via `VITE_API_PROXY_TARGET`).

---

## 15. Docker Deployment

- **Backend ([backend/Dockerfile](backend/Dockerfile)):** Python `3.12-slim`, non-root UID/GID `1000` (`appuser`), installs pinned `requirements.txt`, executes `alembic upgrade head && exec uvicorn ... --proxy-headers`, probes `/api/v1/health`, exposes internal port `8000`.
- **Frontend ([frontend/Dockerfile](frontend/Dockerfile) + [frontend/nginx.conf](frontend/nginx.conf)):** Multi-stage `node:22-alpine` build into unprivileged `nginxinc/nginx-unprivileged:1.27-alpine` (`USER 101`, internal port `8080`). Uses relative `/api/v1` paths so the static bundle contains no hardcoded `localhost` URLs or secrets, and proxies `/api/` to `http://backend:8000`.
- **Persistence:** `postgres_data` volume persists relational state/events; `./outputs:/app/outputs` persists generated `.md` reports directly on the host.

---

## 16. Docker Compose Commands

Ensure `.env` exists with both `TAVILY_API_KEY` and `POSTGRES_PASSWORD` set:

```powershell
# Validate production Compose config
docker compose config -q

# Build & start production stack (UI on http://localhost:8080; backend kept internal)
docker compose up --build -d

# Inspect service health & logs
docker compose ps
docker compose logs -f backend frontend

# Development hot-reload stack (Vite on :5173, Uvicorn on :8000)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build

# Optional containerized Ollama (instead of host Ollama)
$env:CONTAINER_OLLAMA_BASE_URL = "http://ollama:11434"
docker compose --profile ollama up --build -d
docker compose exec ollama ollama pull qwen2.5:3b

# Stop containers while preserving postgres_data and ./outputs
docker compose down
```

---

## 17. API Endpoint Documentation

All endpoints are mounted under `/api/v1`:

| Method & Path | Purpose |
|---|---|
| `GET /api/v1/health` | Fast container liveness check (`{"status": "ok"}`). |
| `GET /api/v1/ready` | Checks PostgreSQL/SQLite, Ollama, configured model, and Tavily key (`200` / `503`). |
| `GET /api/v1/auth/status` | Reports whether workspace authentication is enabled, configured, and active. |
| `POST /api/v1/auth/login` | Validates `access_key` and sets an `HttpOnly` signed session cookie. |
| `POST /api/v1/auth/logout` | Clears the workspace session cookie. |
| `GET /api/v1/dashboard/stats` | Aggregated counts and recent research activity (protected when `AUTH_ENABLED=true`). |
| `POST /api/v1/research` | Validates parameters and queues a background research job (`202 Accepted`). |
| `GET /api/v1/research` | Lists research projects with `search`, `status`, `sort`, `limit`, and `offset`. |
| `GET /api/v1/research/{research_id}` | Full project state including plan, sources, findings, analysis, and report. |
| `GET /api/v1/research/{research_id}/status` | Current execution status, active agent, and progress percentage. |
| `GET /api/v1/research/{research_id}/sources` | Collected sources with optional `source_type` filter. |
| `GET /api/v1/research/{research_id}/analysis` | Detailed analysis, key insights, evidence gaps, and supporting references. |
| `GET /api/v1/research/{research_id}/report` | Markdown report payload and citation list. |
| `GET /api/v1/research/{research_id}/report/download` | Downloads the saved `.md` report attachment. |
| `POST /api/v1/research/{research_id}/cancel` | Cooperatively requests cancellation of pending/running jobs. |
| `DELETE /api/v1/research/{research_id}` | Deletes a project and associated database records (`204 No Content`). |
| `GET /api/v1/research/{research_id}/events` | Live Server-Sent Events stream with `Last-Event-ID` / `after_seq` replay. |

---

## 18. SSE Workflow Explanation

```mermaid
sequenceDiagram
    participant UI as Browser EventSource
    participant Proxy as Nginx (/api/v1/.../events)
    participant API as FastAPI SSE Stream
    participant DB as Persisted Event Table

    UI->>Proxy: GET /events?after_seq=0 (or Last-Event-ID)
    Proxy->>API: Unbuffered HTTP/1.1 stream
    API-->>UI: event: connected
    loop Until terminal event
        API->>DB: Poll sequences > last_seq
        DB-->>API: job_queued / agent_started / agent_completed
        API-->>UI: id: N, event: <type>, data: <JSON>
        API-->>UI: : keepalive (periodic comment frames)
    end
    API-->>UI: workflow_completed / workflow_failed / workflow_cancelled
```

In [frontend/nginx.conf](frontend/nginx.conf), `/api/v1/research/[^/]+/events` disables proxy buffering (`proxy_buffering off`, `proxy_cache off`, `X-Accel-Buffering "no"`) and raises timeouts (`proxy_read_timeout 650s`) so long Ollama reasoning steps stream incrementally without premature connection drops.

---

## 19. Testing Instructions

```powershell
# Backend unit, API, persistence & compatibility tests
.\.venv\Scripts\pytest.exe -v

# CLI & LangGraph compatibility check
.\.venv\Scripts\python.exe -c "import main; from graph.workflow import build_research_graph; g = build_research_graph(); print('CLI OK:', hasattr(main, 'main'), '| Graph nodes:', list(g.nodes))"

# Frontend TypeScript check, production build, Vitest & Playwright E2E
Set-Location "C:\Users\Yash Mehta\Multi-Agent Research System\frontend"
npm run lint
npm run build
npm test
npx playwright install chromium   # one-time setup
npm run test:e2e
```

Automated CI in [.github/workflows/ci.yml](.github/workflows/ci.yml) runs backend tests, Alembic upgrade/downgrade checks, frontend `lint`/`build`/`vitest`/`playwright`, Compose config validation, and Docker image builds on pushes and PRs to `main`.

Automated CD in [.github/workflows/cd.yml](.github/workflows/cd.yml) runs on pushes to `main`, `v*` tags, or manual `workflow_dispatch` (never on pull requests), verifies backend & frontend tests, and publishes immutable `sha-` and `latest` tagged backend/frontend images to GitHub Container Registry (`ghcr.io`) using `GITHUB_TOKEN` (`packages: write`).

---

## 20. Troubleshooting

- **`docker build` / `docker compose` fails with `open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`:** Docker Desktop's Linux engine is not started (or not accessible from the current session). Start Docker Desktop and wait for `Engine running`.
- **Containerized backend cannot reach host Ollama:** Ensure Ollama is running on the host and listening on `0.0.0.0:11434` (`OLLAMA_HOST=0.0.0.0:11434`), or run `docker compose --profile ollama up` with `CONTAINER_OLLAMA_BASE_URL=http://ollama:11434`.
- **Timeouts during local CPU inference:** CPU execution with `qwen2.5:3b` can take ~4–8 minutes per research job. Keep `REQUEST_TIMEOUT_SECONDS=600` and Nginx `proxy_read_timeout 650s` aligned.
- **`alembic upgrade head` fails on an existing pre-Alembic SQLite file:** Use a fresh DB file/volume, or stamp the existing schema once (`alembic stamp head`) before running future migrations.
- **Port `5173` conflict during Playwright E2E:** Playwright is configured in [frontend/playwright.config.ts](frontend/playwright.config.ts) to launch an isolated Vite instance on `127.0.0.1:4179` (override with `PW_PORT`).

---

## 21. Security Considerations

- **Built-In Access Gate & Single-Workspace Scope:** Set `AUTH_ENABLED=true`, `APP_ACCESS_KEY` (>= 8 chars), and `APP_AUTH_SECRET` before exposing the application beyond localhost. When enabled, `/api/v1/dashboard/*` and `/api/v1/research/*` (REST, SSE, and report downloads) fail closed (`401` / `503`) unless authenticated via the signed `HttpOnly` session cookie (`POST /api/v1/auth/login`) or `Authorization: Bearer <APP_ACCESS_KEY>`, with per-IP login failure throttling (`10` attempts / `60s`). Multi-user RBAC and per-user data isolation are not included; place HTTPS + reverse-proxy access control in front for multi-tenant internet exposure.
- **Secret Hygiene:** `.env` is excluded via both `.gitignore` and `.dockerignore`; `Settings` marks `tavily_api_key`, `database_url`, and `langsmith_api_key` with `repr=False`.
- **Container Hardening:** Backend runs as UID `1000` (`appuser`), frontend runs as unprivileged Nginx UID `101`, `backend` exposes no host port in default `docker-compose.yml`, and `POSTGRES_PASSWORD` has no insecure default fallback.
- **Input & HTTP Protections:** Payload limit (`64 KB`), per-IP rate limiting (`240 req/60s` with Uvicorn `--proxy-headers`), explicit CORS origins (`FRONTEND_URL`), security headers (`nosniff`, `DENY`, `Referrer-Policy`), and sanitized Markdown rendering (`rehype-sanitize`).

---

## 22. Known Limitations

- Single embedded worker (`MAX_CONCURRENT_JOBS=1` default) shares the FastAPI process; cooperative cancellation stops between LangGraph nodes rather than interrupting an in-flight Ollama HTTP generation mid-token.
- Rate-limiting state in `RateLimitMiddleware` is stored in-memory per backend process.
- Source credibility/type badges use domain/URL heuristics and require human verification of linked primary sources.

---

## 23. Future Roadmap

- User authentication, role-based access control, and per-user workspace isolation.
- External distributed worker queue (e.g., Redis/Celery or ARQ) for horizontal scaling across multiple backend instances.
- Hosting deployment job (VPS/cloud rollout with GitHub Environments manual approval) building on the published `ghcr.io` images.
- Streaming token-level agent output in addition to stage-level SSE workflow events.
