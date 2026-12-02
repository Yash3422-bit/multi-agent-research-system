"""Research job submission, retrieval, SSE event stream, cancellation, and download endpoints."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from backend.app.schemas.research import (
    CancelResponse,
    ResearchAnalysisResponse,
    ResearchCreateRequest,
    ResearchListResponse,
    ResearchReportResponse,
    ResearchResponse,
    ResearchSourcesResponse,
    ResearchStatusResponse,
)

router = APIRouter()

_TERMINAL_STATUSES = {"completed", "failed", "cancelled"}


@router.post(
    "/research",
    response_model=ResearchResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_research(
    payload: ResearchCreateRequest,
    request: Request,
) -> ResearchResponse:
    """Validate a research question and enqueue a background LangGraph job."""
    service = request.app.state.research_service
    return service.submit_research(payload)


@router.get("/research", response_model=ResearchListResponse)
async def list_research(
    request: Request,
    search: str | None = Query(default=None, max_length=200),
    status_filter: Literal["pending", "running", "completed", "failed", "cancelled"] | None = Query(
        default=None, alias="status"
    ),
    sort: Literal["newest", "oldest"] = Query(default="newest"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ResearchListResponse:
    """List persisted research projects with search, status filtering, sorting, and pagination."""
    service = request.app.state.research_service
    return service.list_research(
        search=search,
        status=status_filter,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.get("/research/{research_id}", response_model=ResearchResponse)
async def get_research(research_id: str, request: Request) -> ResearchResponse:
    """Retrieve a full persisted research project by ID."""
    service = request.app.state.research_service
    record = service.get_research(research_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    return record


@router.get("/research/{research_id}/status", response_model=ResearchStatusResponse)
async def get_research_status(research_id: str, request: Request) -> ResearchStatusResponse:
    """Retrieve current background job status and progress."""
    service = request.app.state.research_service
    job_status = service.get_status(research_id)
    if job_status is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    return job_status


@router.get("/research/{research_id}/sources", response_model=ResearchSourcesResponse)
async def get_research_sources(
    research_id: str,
    request: Request,
    source_type: str | None = Query(default=None, max_length=64),
) -> ResearchSourcesResponse:
    """Retrieve collected sources for a research project."""
    service = request.app.state.research_service
    sources = service.get_sources(research_id, source_type=source_type)
    if sources is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    return sources


@router.get("/research/{research_id}/analysis", response_model=ResearchAnalysisResponse)
async def get_research_analysis(research_id: str, request: Request) -> ResearchAnalysisResponse:
    """Retrieve Analyst Agent findings, insights, and evidence gaps."""
    service = request.app.state.research_service
    analysis = service.get_analysis(research_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    return analysis


@router.get("/research/{research_id}/report", response_model=ResearchReportResponse)
async def get_research_report(research_id: str, request: Request) -> ResearchReportResponse:
    """Retrieve the generated Markdown research report."""
    service = request.app.state.research_service
    report = service.get_report(research_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    return report


@router.get("/research/{research_id}/report/download")
async def download_research_report(research_id: str, request: Request) -> Response:
    """Download the generated Markdown report as a .md attachment."""
    service = request.app.state.research_service
    report = service.get_report(research_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    if not report.final_report.strip():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report has not been generated yet.",
        )
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", research_id)[:36] or "report"
    return Response(
        content=report.final_report,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="research_{safe_id}.md"'},
    )


@router.post("/research/{research_id}/cancel", response_model=CancelResponse)
async def cancel_research(research_id: str, request: Request) -> CancelResponse:
    """Request cooperative cancellation of a pending or running research job."""
    service = request.app.state.research_service
    cancelled = service.cancel_research(research_id)
    if cancelled is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    return cancelled


@router.delete("/research/{research_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_research(research_id: str, request: Request) -> Response:
    """Delete a persisted research project and its related records."""
    service = request.app.state.research_service
    deleted = service.delete_research(research_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/research/{research_id}/events")
async def stream_research_events(
    research_id: str,
    request: Request,
    after_seq: int = Query(default=0, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """Stream persisted research progress events over Server-Sent Events (SSE)."""
    service = request.app.state.research_service
    exists, initial_status, _ = service.get_events_after(research_id, after_seq=0)
    if not exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project '{research_id}' not found.",
        )

    cursor = after_seq
    if last_event_id and last_event_id.strip().isdigit():
        cursor = max(cursor, int(last_event_id.strip()))

    async def _event_generator():
        nonlocal cursor
        idle_ticks = 0
        connect_payload = json.dumps(
            {
                "research_id": research_id,
                "status": initial_status,
                "after_seq": cursor,
            }
        )
        yield f"event: connected\ndata: {connect_payload}\n\n"
        while True:
            if await request.is_disconnected():
                break

            still_exists, current_status, events = service.get_events_after(
                research_id, after_seq=cursor
            )
            if not still_exists:
                break

            for ev in events:
                cursor = ev.sequence_num
                data_json = json.dumps(ev.model_dump(mode="json"))
                yield f"id: {ev.sequence_num}\nevent: {ev.event_type}\ndata: {data_json}\n\n"
                idle_ticks = 0

            if current_status in _TERMINAL_STATUSES:
                break

            idle_ticks += 1
            if idle_ticks >= 10:
                yield ": keepalive\n\n"
                idle_ticks = 0

            await asyncio.sleep(0.25)

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
