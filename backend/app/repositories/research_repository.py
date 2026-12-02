"""Database repository for ResearchProject, ResearchJob, Sources, Reports, and Events."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from backend.app.core.database import session_scope
from backend.app.models.research import (
    ResearchEvent,
    ResearchEvidenceGap,
    ResearchFinding,
    ResearchInsight,
    ResearchJob,
    ResearchProject,
    ResearchReport,
    ResearchSource,
)
from backend.app.schemas.research import (
    DashboardStatsResponse,
    ResearchAnalysisResponse,
    ResearchCreateRequest,
    ResearchEventPayload,
    ResearchListResponse,
    ResearchReportResponse,
    ResearchResponse,
    ResearchSourcesResponse,
    ResearchStatusResponse,
    SourceItem,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def sanitize_url(raw_url: str) -> str:
    """Allow only http/https URLs to prevent unsafe URI schemes."""
    cleaned = str(raw_url or "").strip()
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return cleaned
    return ""


def _to_source_item(row: ResearchSource) -> SourceItem:
    return SourceItem(
        reference_number=row.reference_number,
        title=row.title,
        url=row.url,
        content=row.content,
        source_type=row.source_type,
        source_quality=row.source_quality,
    )


def _to_research_response(project: ResearchProject) -> ResearchResponse:
    sources = [_to_source_item(s) for s in project.sources]
    findings = [f.content for f in project.findings]
    insights = [i.content for i in project.insights]
    gaps = [g.content for g in project.evidence_gaps]
    analysis = project.report.analysis_text if project.report else ""
    final_report = project.report.final_report_markdown if project.report else ""
    errors = [project.error_message] if project.error_message else []

    return ResearchResponse(
        research_id=project.id,
        status=project.status,  # type: ignore[arg-type]
        research_question=project.research_question,
        research_context=project.research_context,
        research_depth=project.research_depth,  # type: ignore[arg-type]
        max_sources=project.max_sources,
        research_plan=list(project.research_plan or []),
        sources=sources,
        research_findings=findings,
        analysis=analysis,
        key_insights=insights,
        evidence_gaps=gaps,
        final_report=final_report,
        errors=errors,
        source_count=len(sources),
        has_report=bool(final_report.strip()),
        created_at=project.created_at,
        started_at=project.started_at,
        completed_at=project.completed_at,
        duration_seconds=project.duration_seconds,
    )


class ResearchRepository:
    """Parameterized SQLAlchemy repository managing research lifecycle persistence."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def _next_sequence_num(self, session: Session, project_id: str) -> int:
        current = session.scalar(
            select(func.max(ResearchEvent.sequence_num)).where(
                ResearchEvent.project_id == project_id
            )
        )
        return (current or 0) + 1

    def _append_event(
        self,
        session: Session,
        *,
        project_id: str,
        event_type: str,
        status: str,
        message: str,
        agent_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> ResearchEvent:
        seq = self._next_sequence_num(session, project_id)
        event = ResearchEvent(
            project_id=project_id,
            sequence_num=seq,
            event_type=event_type,
            agent_name=agent_name,
            status=status,
            message=message,
            payload=payload or {},
        )
        session.add(event)
        session.flush()
        return event

    def create_project_with_job(
        self,
        payload: ResearchCreateRequest,
        research_plan: list[str],
    ) -> ResearchResponse:
        """Create a queued ResearchProject, ResearchJob, and initial event atomically."""
        with session_scope(self.session_factory) as session:
            project = ResearchProject(
                research_question=payload.research_question,
                research_context=payload.research_context,
                research_depth=payload.research_depth,
                max_sources=payload.max_sources,
                search_preferences=list(payload.search_preferences),
                research_plan=research_plan,
                status="pending",
            )
            session.add(project)
            session.flush()

            job = ResearchJob(
                project_id=project.id,
                status="pending",
                current_agent=None,
                progress_percent=0,
                cancel_requested=False,
            )
            session.add(job)

            self._append_event(
                session,
                project_id=project.id,
                event_type="job_queued",
                status="pending",
                message="Research job queued and waiting for worker.",
                payload={"research_question": payload.research_question},
            )
            session.flush()

            loaded = self._load_project(session, project.id)
            assert loaded is not None
            return _to_research_response(loaded)

    def _load_project(self, session: Session, project_id: str) -> ResearchProject | None:
        stmt = (
            select(ResearchProject)
            .where(ResearchProject.id == project_id)
            .options(
                selectinload(ResearchProject.sources),
                selectinload(ResearchProject.findings),
                selectinload(ResearchProject.insights),
                selectinload(ResearchProject.evidence_gaps),
                selectinload(ResearchProject.report),
                selectinload(ResearchProject.job),
            )
        )
        return session.scalar(stmt)

    def claim_next_pending_job(self) -> dict[str, Any] | None:
        """Claim the oldest pending job and return its execution inputs, or None."""
        with session_scope(self.session_factory) as session:
            job = session.scalar(
                select(ResearchJob)
                .where(ResearchJob.status == "pending")
                .order_by(ResearchJob.created_at.asc())
                .limit(1)
            )
            if job is None:
                return None

            project = session.get(ResearchProject, job.project_id)
            if project is None:
                return None

            if job.cancel_requested:
                now = _utcnow()
                job.status = "cancelled"
                job.completed_at = now
                project.status = "cancelled"
                project.completed_at = now
                self._append_event(
                    session,
                    project_id=project.id,
                    event_type="workflow_cancelled",
                    status="cancelled",
                    message="Research job cancelled before execution started.",
                )
                return None

            now = _utcnow()
            job.status = "running"
            job.started_at = now
            job.current_agent = "researcher"
            job.progress_percent = 10

            project.status = "running"
            project.started_at = now

            self._append_event(
                session,
                project_id=project.id,
                event_type="workflow_started",
                status="running",
                message="Research workflow started.",
            )
            self._append_event(
                session,
                project_id=project.id,
                event_type="agent_started",
                agent_name="researcher",
                status="running",
                message="Researcher Agent is searching and filtering sources.",
                payload={"progress_percent": 10},
            )

            return {
                "project_id": project.id,
                "job_id": job.id,
                "research_question": project.research_question,
                "research_plan": list(project.research_plan or []),
                "research_depth": project.research_depth,
                "max_sources": project.max_sources,
            }

    def is_cancel_requested(self, project_id: str) -> bool:
        """Check whether cooperative cancellation was requested for a project."""
        with session_scope(self.session_factory) as session:
            flag = session.scalar(
                select(ResearchJob.cancel_requested).where(ResearchJob.project_id == project_id)
            )
            return bool(flag)

    def record_agent_progress(
        self,
        *,
        project_id: str,
        completed_agent: str,
        next_agent: str | None,
        progress_percent: int,
        completed_message: str,
        next_message: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Record agent completion and optional next-agent start events."""
        with session_scope(self.session_factory) as session:
            job = session.scalar(
                select(ResearchJob).where(ResearchJob.project_id == project_id)
            )
            if job is not None:
                job.current_agent = next_agent
                job.progress_percent = progress_percent

            self._append_event(
                session,
                project_id=project_id,
                event_type="agent_completed",
                agent_name=completed_agent,
                status="completed",
                message=completed_message,
                payload=payload,
            )
            if next_agent and next_message:
                self._append_event(
                    session,
                    project_id=project_id,
                    event_type="agent_started",
                    agent_name=next_agent,
                    status="running",
                    message=next_message,
                    payload={"progress_percent": progress_percent},
                )

    def save_completed_research(
        self,
        *,
        project_id: str,
        final_state: dict[str, Any],
        duration_seconds: float,
    ) -> None:
        """Persist sources, findings, insights, gaps, and report atomically."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None:
                return

            now = _utcnow()
            project.status = "completed"
            project.completed_at = now
            project.duration_seconds = duration_seconds
            project.error_message = None

            project.sources.clear()
            raw_sources = final_state.get("sources") or []
            ref_num = 0
            for raw in raw_sources:
                if not isinstance(raw, dict):
                    continue
                safe_url = sanitize_url(str(raw.get("url", "")))
                if not safe_url:
                    continue
                ref_num += 1
                project.sources.append(
                    ResearchSource(
                        reference_number=ref_num,
                        title=str(raw.get("title") or "Untitled source")[:500],
                        url=safe_url[:2048],
                        content=str(raw.get("content") or ""),
                        source_type=str(raw.get("source_type") or "other_or_unverified")[:64],
                        source_quality=str(raw.get("source_quality") or "unverified")[:64],
                    )
                )

            project.findings.clear()
            for idx, item in enumerate(final_state.get("research_findings") or []):
                text = str(item).strip()
                if text:
                    project.findings.append(ResearchFinding(order_index=idx, content=text))

            project.insights.clear()
            for idx, item in enumerate(final_state.get("key_insights") or []):
                text = str(item).strip()
                if text:
                    project.insights.append(ResearchInsight(order_index=idx, content=text))

            project.evidence_gaps.clear()
            for idx, item in enumerate(final_state.get("evidence_gaps") or []):
                text = str(item).strip()
                if text:
                    project.evidence_gaps.append(ResearchEvidenceGap(order_index=idx, content=text))

            project.report = ResearchReport(
                analysis_text=str(final_state.get("analysis") or ""),
                final_report_markdown=str(final_state.get("final_report") or ""),
            )

            if project.job is not None:
                project.job.status = "completed"
                project.job.current_agent = None
                project.job.progress_percent = 100
                project.job.completed_at = now
                project.job.error_detail = None

            self._append_event(
                session,
                project_id=project_id,
                event_type="workflow_completed",
                status="completed",
                message="Research workflow completed.",
                payload={
                    "source_count": ref_num,
                    "duration_seconds": duration_seconds,
                },
            )

    def mark_failed(
        self,
        *,
        project_id: str,
        error_message: str,
        duration_seconds: float | None = None,
    ) -> None:
        """Mark project and job failed and emit a failure SSE event."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None:
                return
            now = _utcnow()
            project.status = "failed"
            project.completed_at = now
            project.duration_seconds = duration_seconds
            project.error_message = error_message

            if project.job is not None:
                project.job.status = "failed"
                project.job.current_agent = None
                project.job.completed_at = now
                project.job.error_detail = error_message

            self._append_event(
                session,
                project_id=project_id,
                event_type="workflow_failed",
                status="failed",
                message=error_message[:500],
            )

    def mark_cancelled(
        self,
        *,
        project_id: str,
        duration_seconds: float | None = None,
    ) -> None:
        """Mark project and job cancelled and emit a cancellation SSE event."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None:
                return
            now = _utcnow()
            project.status = "cancelled"
            project.completed_at = now
            project.duration_seconds = duration_seconds

            if project.job is not None:
                project.job.status = "cancelled"
                project.job.current_agent = None
                project.job.completed_at = now

            self._append_event(
                session,
                project_id=project_id,
                event_type="workflow_cancelled",
                status="cancelled",
                message="Research job cancelled.",
            )

    def request_cancellation(self, project_id: str) -> ResearchStatusResponse | None:
        """Request cooperative cancellation for a pending or running job."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None or project.job is None:
                return None

            job = project.job
            if job.status in {"completed", "failed", "cancelled"}:
                return self._to_status_response(project, job)

            job.cancel_requested = True
            if job.status == "pending":
                now = _utcnow()
                job.status = "cancelled"
                job.completed_at = now
                project.status = "cancelled"
                project.completed_at = now
                self._append_event(
                    session,
                    project_id=project.id,
                    event_type="workflow_cancelled",
                    status="cancelled",
                    message="Pending research job cancelled.",
                )
            else:
                self._append_event(
                    session,
                    project_id=project.id,
                    event_type="cancellation_requested",
                    agent_name=job.current_agent,
                    status="running",
                    message="Cancellation requested; stopping after active step.",
                )
            session.flush()
            return self._to_status_response(project, job)

    def recover_orphaned_running_jobs(self) -> int:
        """Mark stale 'running' jobs left by a previous process crash as failed."""
        with session_scope(self.session_factory) as session:
            running_jobs = list(
                session.scalars(select(ResearchJob).where(ResearchJob.status == "running"))
            )
            now = _utcnow()
            for job in running_jobs:
                job.status = "failed"
                job.current_agent = None
                job.completed_at = now
                job.error_detail = "Server restarted while job was running."
                project = session.get(ResearchProject, job.project_id)
                if project is not None:
                    project.status = "failed"
                    project.completed_at = now
                    project.error_message = job.error_detail
                self._append_event(
                    session,
                    project_id=job.project_id,
                    event_type="workflow_failed",
                    status="failed",
                    message="Server restarted while job was running.",
                )
            return len(running_jobs)

    def _to_status_response(
        self,
        project: ResearchProject,
        job: ResearchJob,
    ) -> ResearchStatusResponse:
        return ResearchStatusResponse(
            research_id=project.id,
            job_id=job.id,
            status=job.status,  # type: ignore[arg-type]
            current_agent=job.current_agent,
            progress_percent=job.progress_percent,
            cancel_requested=job.cancel_requested,
            error_detail=job.error_detail,
            created_at=job.created_at,
            started_at=job.started_at,
            completed_at=job.completed_at,
            duration_seconds=project.duration_seconds,
        )

    def get_project(self, project_id: str) -> ResearchResponse | None:
        """Fetch full project details by ID."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            return _to_research_response(project) if project else None

    def get_status(self, project_id: str) -> ResearchStatusResponse | None:
        """Fetch job status for a project."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None or project.job is None:
                return None
            return self._to_status_response(project, project.job)

    def get_sources(
        self,
        project_id: str,
        *,
        source_type: str | None = None,
    ) -> ResearchSourcesResponse | None:
        """Fetch collected sources for a project, optionally filtered by source_type."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None:
                return None
            sources = [_to_source_item(s) for s in project.sources]
            if source_type:
                sources = [s for s in sources if s.source_type == source_type]
            return ResearchSourcesResponse(
                research_id=project.id,
                sources=sources,
                total=len(sources),
            )

    def get_analysis(self, project_id: str) -> ResearchAnalysisResponse | None:
        """Fetch Analyst Agent insights, gaps, and supporting references."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None:
                return None
            return ResearchAnalysisResponse(
                research_id=project.id,
                analysis=project.report.analysis_text if project.report else "",
                key_insights=[i.content for i in project.insights],
                evidence_gaps=[g.content for g in project.evidence_gaps],
                supporting_references=[_to_source_item(s) for s in project.sources],
            )

    def get_report(self, project_id: str) -> ResearchReportResponse | None:
        """Fetch generated Markdown report and sources."""
        with session_scope(self.session_factory) as session:
            project = self._load_project(session, project_id)
            if project is None:
                return None
            return ResearchReportResponse(
                research_id=project.id,
                research_question=project.research_question,
                final_report=project.report.final_report_markdown if project.report else "",
                sources=[_to_source_item(s) for s in project.sources],
                created_at=project.report.created_at if project.report else None,
            )

    def get_events_after(
        self,
        project_id: str,
        *,
        after_seq: int = 0,
    ) -> tuple[bool, str | None, list[ResearchEventPayload]]:
        """Return (project_exists, current_status, new_events_after_seq)."""
        with session_scope(self.session_factory) as session:
            project = session.get(ResearchProject, project_id)
            if project is None:
                return False, None, []
            rows = list(
                session.scalars(
                    select(ResearchEvent)
                    .where(
                        ResearchEvent.project_id == project_id,
                        ResearchEvent.sequence_num > after_seq,
                    )
                    .order_by(ResearchEvent.sequence_num.asc())
                )
            )
            events = [
                ResearchEventPayload(
                    research_id=row.project_id,
                    sequence_num=row.sequence_num,
                    event_type=row.event_type,
                    agent_name=row.agent_name,
                    status=row.status,
                    message=row.message,
                    payload=dict(row.payload or {}),
                    created_at=row.created_at,
                )
                for row in rows
            ]
            return True, project.status, events

    def list_projects(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        sort: str = "newest",
        limit: int = 20,
        offset: int = 0,
    ) -> ResearchListResponse:
        """List persisted research projects with search, status filter, sort, and pagination."""
        with session_scope(self.session_factory) as session:
            stmt = select(ResearchProject).options(
                selectinload(ResearchProject.sources),
                selectinload(ResearchProject.findings),
                selectinload(ResearchProject.insights),
                selectinload(ResearchProject.evidence_gaps),
                selectinload(ResearchProject.report),
            )
            count_stmt = select(func.count(ResearchProject.id))

            if search and search.strip():
                pattern = f"%{search.strip()}%"
                stmt = stmt.where(ResearchProject.research_question.ilike(pattern))
                count_stmt = count_stmt.where(ResearchProject.research_question.ilike(pattern))

            if status and status.strip():
                stmt = stmt.where(ResearchProject.status == status.strip())
                count_stmt = count_stmt.where(ResearchProject.status == status.strip())

            order_col = (
                ResearchProject.created_at.asc()
                if sort == "oldest"
                else ResearchProject.created_at.desc()
            )
            stmt = stmt.order_by(order_col).offset(offset).limit(limit)

            total = int(session.scalar(count_stmt) or 0)
            projects = list(session.scalars(stmt))
            return ResearchListResponse(
                items=[_to_research_response(p) for p in projects],
                total=total,
                limit=limit,
                offset=offset,
            )

    def delete_project(self, project_id: str) -> bool:
        """Delete a research project and its cascaded rows."""
        with session_scope(self.session_factory) as session:
            project = session.get(ResearchProject, project_id)
            if project is None:
                return False
            session.delete(project)
            return True

    def get_dashboard_stats(self) -> DashboardStatsResponse:
        """Aggregate real database statistics and recent projects for the dashboard."""
        with session_scope(self.session_factory) as session:
            total_projects = int(session.scalar(select(func.count(ResearchProject.id))) or 0)
            completed_projects = int(
                session.scalar(
                    select(func.count(ResearchProject.id)).where(
                        ResearchProject.status == "completed"
                    )
                )
                or 0
            )
            running_projects = int(
                session.scalar(
                    select(func.count(ResearchProject.id)).where(
                        ResearchProject.status.in_(["pending", "running"])
                    )
                )
                or 0
            )
            failed_projects = int(
                session.scalar(
                    select(func.count(ResearchProject.id)).where(
                        ResearchProject.status == "failed"
                    )
                )
                or 0
            )
            total_sources = int(session.scalar(select(func.count(ResearchSource.id))) or 0)
            reports_generated = int(
                session.scalar(
                    select(func.count(ResearchReport.id)).where(
                        ResearchReport.final_report_markdown != ""
                    )
                )
                or 0
            )
            recent_stmt = (
                select(ResearchProject)
                .options(
                    selectinload(ResearchProject.sources),
                    selectinload(ResearchProject.findings),
                    selectinload(ResearchProject.insights),
                    selectinload(ResearchProject.evidence_gaps),
                    selectinload(ResearchProject.report),
                )
                .order_by(ResearchProject.created_at.desc())
                .limit(5)
            )
            recent = [_to_research_response(p) for p in session.scalars(recent_stmt)]
            return DashboardStatsResponse(
                total_projects=total_projects,
                completed_projects=completed_projects,
                running_projects=running_projects,
                failed_projects=failed_projects,
                total_sources_collected=total_sources,
                reports_generated=reports_generated,
                recent_activity=recent,
            )
