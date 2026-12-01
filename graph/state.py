"""Shared state definition for the Multi-Agent Research System."""

from typing import Any, TypedDict


class ResearchState(TypedDict):
    """Information shared between all research agents."""

    research_question: str

    research_plan: list[str]

    sources: list[dict[str, Any]]

    research_findings: list[str]

    analysis: str

    key_insights: list[str]

    evidence_gaps: list[str]

    final_report: str

    errors: list[str]
