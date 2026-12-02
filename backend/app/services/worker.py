"""Database-backed background worker executing LangGraph research jobs."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
import logging
import threading
import time
from typing import Any

from backend.app.core.config import Settings
from backend.app.repositories.research_repository import ResearchRepository
from graph.state import ResearchState
from graph.workflow import build_research_graph

logger = logging.getLogger("research_platform.worker")


class ResearchWorker:
    """Polls ResearchJob rows and streams build_research_graph() executions."""

    def __init__(
        self,
        *,
        repository: ResearchRepository,
        settings: Settings,
    ) -> None:
        self.repository = repository
        self.settings = settings
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._executor = ThreadPoolExecutor(
            max_workers=settings.max_concurrent_jobs,
            thread_name_prefix="research-worker",
        )
        self._active_futures: set[Future] = set()
        self._futures_lock = threading.Lock()

    def start(self) -> None:
        """Start the background polling loop thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        self.repository.recover_orphaned_running_jobs()
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._poll_loop,
            name="research-job-poller",
            daemon=True,
        )
        self._thread.start()
        logger.info("ResearchWorker started (max_concurrent_jobs=%s)", self.settings.max_concurrent_jobs)

    def stop(self, timeout: float = 5.0) -> None:
        """Signal the worker loop to stop and wait briefly for cleanup."""
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        self._executor.shutdown(wait=False, cancel_futures=False)
        logger.info("ResearchWorker stopped.")

    def _active_count(self) -> int:
        with self._futures_lock:
            done = {f for f in self._active_futures if f.done()}
            self._active_futures -= done
            return len(self._active_futures)

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                if self._active_count() < self.settings.max_concurrent_jobs:
                    job_payload = self.repository.claim_next_pending_job()
                    if job_payload is not None:
                        future = self._executor.submit(self.process_job, job_payload)
                        with self._futures_lock:
                            self._active_futures.add(future)
                        continue
            except Exception as exc:
                logger.exception("Worker polling error: %s", type(exc).__name__)
            self._stop_event.wait(self.settings.worker_poll_interval_seconds)

    def run_once(self) -> bool:
        """Claim and execute at most one pending job synchronously (useful for tests)."""
        job_payload = self.repository.claim_next_pending_job()
        if job_payload is None:
            return False
        self.process_job(job_payload)
        return True

    def process_job(self, job_payload: dict[str, Any]) -> None:
        """Execute one claimed research job using graph.stream(..., stream_mode='updates')."""
        project_id = str(job_payload["project_id"])
        start = time.perf_counter()

        initial_state: ResearchState = {
            "research_question": str(job_payload["research_question"]),
            "research_plan": list(job_payload.get("research_plan") or []),
            "sources": [],
            "research_findings": [],
            "analysis": "",
            "key_insights": [],
            "evidence_gaps": [],
            "final_report": "",
            "errors": [],
        }
        run_config = {
            "configurable": {
                "search_depth": str(job_payload.get("research_depth") or "basic"),
                "max_sources": int(job_payload.get("max_sources") or 8),
            }
        }
        accumulated: dict[str, Any] = dict(initial_state)

        try:
            graph = build_research_graph()
            for event in graph.stream(initial_state, config=run_config, stream_mode="updates"):
                if self.repository.is_cancel_requested(project_id) or self._stop_event.is_set():
                    elapsed = round(time.perf_counter() - start, 2)
                    self.repository.mark_cancelled(project_id=project_id, duration_seconds=elapsed)
                    return

                elapsed_so_far = time.perf_counter() - start
                if elapsed_so_far > self.settings.request_timeout_seconds:
                    raise TimeoutError("Research execution exceeded configured timeout.")

                for agent_name, updates in event.items():
                    if not isinstance(updates, dict):
                        continue
                    accumulated.update(updates)

                    if agent_name == "researcher":
                        errors = updates.get("errors") or []
                        sources = updates.get("sources") or []
                        if errors and not sources:
                            raise RuntimeError(str(errors[0]))
                        self.repository.record_agent_progress(
                            project_id=project_id,
                            completed_agent="researcher",
                            next_agent="analyst",
                            progress_percent=45,
                            completed_message=f"Researcher Agent collected {len(sources)} unique sources.",
                            next_message="Analyst Agent is evaluating evidence and extracting insights.",
                            payload={"source_count": len(sources)},
                        )
                    elif agent_name == "analyst":
                        insights = updates.get("key_insights") or []
                        gaps = updates.get("evidence_gaps") or []
                        self.repository.record_agent_progress(
                            project_id=project_id,
                            completed_agent="analyst",
                            next_agent="writer",
                            progress_percent=75,
                            completed_message=(
                                f"Analyst Agent extracted {len(insights)} insights and {len(gaps)} gaps."
                            ),
                            next_message="Writer Agent is compiling the final cited Markdown report.",
                            payload={"insight_count": len(insights), "gap_count": len(gaps)},
                        )
                    elif agent_name == "writer":
                        self.repository.record_agent_progress(
                            project_id=project_id,
                            completed_agent="writer",
                            next_agent=None,
                            progress_percent=95,
                            completed_message="Writer Agent generated the structured Markdown report.",
                        )

                if self.repository.is_cancel_requested(project_id):
                    elapsed = round(time.perf_counter() - start, 2)
                    self.repository.mark_cancelled(project_id=project_id, duration_seconds=elapsed)
                    return

            if not str(accumulated.get("final_report") or "").strip():
                raise RuntimeError("Research workflow finished without generating a report.")

            elapsed = round(time.perf_counter() - start, 2)
            self.repository.save_completed_research(
                project_id=project_id,
                final_state=accumulated,
                duration_seconds=elapsed,
            )
        except TimeoutError as exc:
            elapsed = round(time.perf_counter() - start, 2)
            self.repository.mark_failed(
                project_id=project_id,
                error_message=str(exc),
                duration_seconds=elapsed,
            )
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 2)
            logger.exception("Research job %s failed: %s", project_id, type(exc).__name__)
            safe_msg = (
                str(exc)
                if "No sufficiently relevant sources" in str(exc)
                else "Research workflow execution failed. Check Ollama/Tavily readiness and server logs."
            )
            self.repository.mark_failed(
                project_id=project_id,
                error_message=safe_msg,
                duration_seconds=elapsed,
            )
