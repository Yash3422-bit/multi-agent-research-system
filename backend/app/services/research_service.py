"""Service layer coordinating research submission, retrieval, cancellation, and stats."""

from __future__ import annotations

from backend.app.repositories.research_repository import ResearchRepository
from backend.app.schemas.research import (
    CancelResponse,
    DashboardStatsResponse,
    ResearchAnalysisResponse,
    ResearchCreateRequest,
    ResearchEventPayload,
    ResearchListResponse,
    ResearchReportResponse,
    ResearchResponse,
    ResearchSourcesResponse,
    ResearchStatusResponse,
)


def build_research_queries(payload: ResearchCreateRequest) -> list[str]:
    """Build up to 3 focused search queries from the user's question and preferences."""
    question = payload.research_question
    queries: list[str] = [question]

    if payload.research_context:
        queries.append(f"{question} {payload.research_context}"[:250])

    for pref in payload.search_preferences:
        queries.append(f"{question} {pref}"[:250])

    if len(queries) == 1:
        queries.append(f"{question} key developments applications")
        queries.append(f"{question} challenges limitations evidence")

    deduped: list[str] = []
    seen: set[str] = set()
    for query in queries:
        key = query.lower()
        if key not in seen:
            seen.add(key)
            deduped.append(query)
        if len(deduped) >= 3:
            break
    return deduped


class ResearchService:
    """Facade over ResearchRepository for FastAPI routes."""

    def __init__(self, repository: ResearchRepository) -> None:
        self.repository = repository

    def submit_research(self, payload: ResearchCreateRequest) -> ResearchResponse:
        """Persist a new research project and queue its background job immediately."""
        plan = build_research_queries(payload)
        return self.repository.create_project_with_job(payload, plan)

    def get_research(self, research_id: str) -> ResearchResponse | None:
        return self.repository.get_project(research_id)

    def list_research(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        sort: str = "newest",
        limit: int = 20,
        offset: int = 0,
    ) -> ResearchListResponse:
        return self.repository.list_projects(
            search=search,
            status=status,
            sort=sort,
            limit=limit,
            offset=offset,
        )

    def get_status(self, research_id: str) -> ResearchStatusResponse | None:
        return self.repository.get_status(research_id)

    def get_sources(
        self,
        research_id: str,
        *,
        source_type: str | None = None,
    ) -> ResearchSourcesResponse | None:
        return self.repository.get_sources(research_id, source_type=source_type)

    def get_analysis(self, research_id: str) -> ResearchAnalysisResponse | None:
        return self.repository.get_analysis(research_id)

    def get_report(self, research_id: str) -> ResearchReportResponse | None:
        return self.repository.get_report(research_id)

    def get_events_after(
        self,
        research_id: str,
        *,
        after_seq: int = 0,
    ) -> tuple[bool, str | None, list[ResearchEventPayload]]:
        return self.repository.get_events_after(research_id, after_seq=after_seq)

    def cancel_research(self, research_id: str) -> CancelResponse | None:
        updated = self.repository.request_cancellation(research_id)
        if updated is None:
            return None
        msg = (
            "Pending job cancelled."
            if updated.status == "cancelled"
            else (
                f"Job already {updated.status}."
                if updated.status in {"completed", "failed"}
                else "Cancellation requested; job will stop after current step."
            )
        )
        return CancelResponse(
            research_id=research_id,
            status=updated.status,
            cancel_requested=updated.cancel_requested,
            message=msg,
        )

    def delete_research(self, research_id: str) -> bool:
        return self.repository.delete_project(research_id)

    def get_dashboard_stats(self) -> DashboardStatsResponse:
        return self.repository.get_dashboard_stats()
