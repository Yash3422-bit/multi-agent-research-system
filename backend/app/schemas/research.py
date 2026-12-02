"""Pydantic schemas for health, readiness, research workflow, SSE, and dashboard APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class HealthResponse(BaseModel):
    """Basic liveness check response."""

    status: Literal["ok"] = "ok"
    service: str
    version: str


class DependencyStatus(BaseModel):
    """Status of an individual dependency."""

    status: Literal["ok", "unavailable", "unconfigured"]
    detail: str


class ReadyResponse(BaseModel):
    """Readiness check response across database, Ollama, model, and Tavily."""

    status: Literal["ready", "degraded"]
    checks: dict[str, DependencyStatus]


class ResearchCreateRequest(BaseModel):
    """Validated payload to submit a multi-agent research job."""

    research_question: str = Field(
        ...,
        min_length=5,
        max_length=500,
        description="Primary research question to investigate.",
    )
    research_context: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional domain context or focus constraints.",
    )
    research_depth: Literal["basic", "advanced"] = Field(
        default="basic",
        description="Tavily search depth.",
    )
    max_sources: int = Field(
        default=8,
        ge=1,
        le=20,
        description="Maximum deduplicated sources passed to analysis.",
    )
    search_preferences: list[str] = Field(
        default_factory=list,
        max_length=5,
        description="Optional focus keywords or subtopic hints.",
    )

    @field_validator("research_question")
    @classmethod
    def _validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Research question must contain at least 5 non-whitespace characters.")
        return cleaned

    @field_validator("research_context")
    @classmethod
    def _clean_context(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("search_preferences")
    @classmethod
    def _clean_preferences(cls, items: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in items:
            stripped = item.strip()
            if stripped:
                if len(stripped) > 120:
                    raise ValueError("Each search preference must be at most 120 characters.")
                cleaned.append(stripped)
        return cleaned


class SourceItem(BaseModel):
    """Normalized source record produced by Researcher Agent."""

    reference_number: int = 1
    title: str
    url: str
    content: str = ""
    source_type: str = "other_or_unverified"
    source_quality: str = "unverified"


class ResearchResponse(BaseModel):
    """Full research project response."""

    research_id: str
    status: Literal["pending", "running", "completed", "failed", "cancelled"]
    research_question: str
    research_context: str | None = None
    research_depth: Literal["basic", "advanced"] = "basic"
    max_sources: int = 8
    research_plan: list[str] = Field(default_factory=list)
    sources: list[SourceItem] = Field(default_factory=list)
    research_findings: list[str] = Field(default_factory=list)
    analysis: str = ""
    key_insights: list[str] = Field(default_factory=list)
    evidence_gaps: list[str] = Field(default_factory=list)
    final_report: str = ""
    errors: list[str] = Field(default_factory=list)
    source_count: int = 0
    has_report: bool = False
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_seconds: float | None = None


class ResearchListResponse(BaseModel):
    """Paginated/listed summary of persisted research projects."""

    items: list[ResearchResponse]
    total: int
    limit: int = 20
    offset: int = 0


class ResearchStatusResponse(BaseModel):
    """Current background job execution status."""

    research_id: str
    job_id: str
    status: Literal["pending", "running", "completed", "failed", "cancelled"]
    current_agent: str | None = None
    progress_percent: int = 0
    cancel_requested: bool = False
    error_detail: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_seconds: float | None = None


class ResearchSourcesResponse(BaseModel):
    """Collected sources for a research project."""

    research_id: str
    sources: list[SourceItem]
    total: int


class ResearchAnalysisResponse(BaseModel):
    """Analyst Agent output with supporting references."""

    research_id: str
    analysis: str
    key_insights: list[str]
    evidence_gaps: list[str]
    supporting_references: list[SourceItem]


class ResearchReportResponse(BaseModel):
    """Generated Markdown report and references."""

    research_id: str
    research_question: str
    final_report: str
    sources: list[SourceItem]
    created_at: datetime | None = None


class CancelResponse(BaseModel):
    """Job cancellation acknowledgement."""

    research_id: str
    status: str
    cancel_requested: bool
    message: str


class ResearchEventPayload(BaseModel):
    """Single persisted SSE progress event."""

    research_id: str
    sequence_num: int
    event_type: str
    agent_name: str | None = None
    status: str
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class DashboardStatsResponse(BaseModel):
    """Real database-backed dashboard metrics."""

    total_projects: int
    completed_projects: int
    running_projects: int
    failed_projects: int
    total_sources_collected: int
    reports_generated: int
    recent_activity: list[ResearchResponse]


class ErrorResponse(BaseModel):
    """Sanitized API error response."""

    error: str
    detail: str


class AuthLoginRequest(BaseModel):
    """Workspace access-key login request."""

    access_key: str = Field(..., min_length=1, max_length=256)


class AuthStatusResponse(BaseModel):
    """Current workspace authentication state."""

    auth_enabled: bool
    authenticated: bool
    configured: bool
