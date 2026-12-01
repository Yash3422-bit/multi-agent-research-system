"""Analyst Agent: analyzes research findings using source evidence."""

import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from langchain_ollama import ChatOllama

from graph.state import ResearchState


load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")



def _format_source_entries(sources):
    """Format source evidence while preserving original reference numbers."""
    source_entries = []

    for index, source in enumerate(sources, start=1):
        if not isinstance(source, dict):
            continue

        title = str(source.get("title", "Untitled source")).strip()
        url = str(source.get("url", "")).strip()
        content = str(source.get("content", "")).strip()
        source_type = str(
            source.get("source_type", "other_or_unverified")
        ).strip()
        source_quality = str(
            source.get("source_quality", "unverified")
        ).strip()

        source_entries.append(
            f"[{index}] Title: {title}\n"
            f"URL: {url}\n"
            f"Source type: {source_type}\n"
            f"Preliminary quality label: {source_quality}\n"
            f"Evidence excerpt: {content[:450]}"
        )

    return "\n\n".join(source_entries)


def analyst_agent(state: ResearchState) -> dict:
    """Analyze research findings and connect insights to source evidence."""

    start_time = time.time()

    question = state.get("research_question", "")
    findings = state.get("research_findings", [])
    sources = state.get("sources", [])

    print("\n[Analyst] Starting Analyst Agent...", flush=True)

    if isinstance(findings, str):
        findings = [findings]

    if not findings:
        return {
            "analysis": "Analysis could not be performed because no research findings were provided.",
            "key_insights": [],
            "evidence_gaps": ["No research findings available."],
        }

    if not isinstance(sources, list):
        sources = []

    research_text = "\n\n".join(
        str(item).strip()
        for item in findings
        if item is not None and str(item).strip()
    )

    source_text = _format_source_entries(sources)

    model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    base_url = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434",
    )

    llm = ChatOllama(
        model=model,
        base_url=base_url,
        temperature=0,
        num_predict=750,
    )

    prompt = f"""
You are a careful and evidence-driven Research Analyst.

RESEARCH QUESTION:
{question}

RESEARCHER FINDINGS:
{research_text}

AVAILABLE SOURCE EVIDENCE:
{source_text if source_text else "No source evidence is available."}

YOUR TASK:
Critically evaluate the findings using the available source evidence.

SOURCE QUALITY EVALUATION:
- Treat source type and preliminary quality labels as heuristic hints only.
- Do not assume a source is trustworthy, accurate, or peer-reviewed based on its domain or label.
- Evaluate the actual evidence excerpt and its relevance to each claim.
- Distinguish primary research, official documentation, and commentary where the supplied information allows.
- Give greater weight to directly relevant, specific evidence than to unsupported general statements.
- If the supplied excerpt does not establish a source's methodology or credibility, explicitly acknowledge that limitation.
- Never reject or accept a claim solely because of its source quality label.

Return exactly these three sections:

ANALYSIS:
- Explain the main findings and patterns.
- Distinguish directly supported claims from assumptions.
- Discuss important limitations and conflicting evidence.
- Add source citations such as [1] or [2] after supported claims.
- Do not cite a source unless its provided information supports the claim.

KEY INSIGHTS:
- Provide 3 to 5 meaningful insights.
- Each insight must be specific and useful.
- Include source citations where supporting evidence exists.
- Clearly label an insight as an observation or an inference when appropriate.
- Use one insight per line, starting with "- ".

EVIDENCE GAPS:
- Identify unsupported claims, missing evidence, contradictions,
  methodological limitations, and unanswered questions.
- Do not invent contradictions or missing information.
- Provide 3 to 5 gaps, one per line, starting with "- ".

STRICT RULES:
- Never invent facts, statistics, research findings, or citations.
- Only use the supplied source reference numbers.
- Do not assume that a source supports a claim just because its title is relevant.
- If the available excerpts are insufficient, explicitly say so.
- Do not present general knowledge as a finding from the collected sources.
- Use clear, professional language.
"""

    print(f"[Analyst] Sending evidence to Ollama ({model})...", flush=True)

    response = llm.invoke(prompt)
    content = str(response.content)

    print("[Analyst] Processing model response...", flush=True)

    sections = {
        "analysis": [],
        "key_insights": [],
        "evidence_gaps": [],
    }

    current_section = None

    for line in content.splitlines():
        stripped = line.strip()

        heading = re.sub(r"[*#_`]", "", stripped)
        heading = heading.strip().rstrip(":").strip().upper()

        if heading in {"ANALYSIS", "KEY INSIGHTS", "EVIDENCE GAPS"}:
            current_section = heading
            continue

        if not stripped or current_section is None:
            continue

        if current_section == "ANALYSIS":
            sections["analysis"].append(stripped)

        elif current_section in {"KEY INSIGHTS", "EVIDENCE GAPS"}:
            cleaned = re.sub(r"^[-*•]\s*", "", stripped)
            cleaned = re.sub(r"^\d+[.)]\s*", "", cleaned)

            if cleaned:
                target = (
                    "key_insights"
                    if current_section == "KEY INSIGHTS"
                    else "evidence_gaps"
                )
                sections[target].append(cleaned)

    analysis = "\n".join(sections["analysis"]).strip()
    key_insights = sections["key_insights"]
    evidence_gaps = sections["evidence_gaps"]

    if not analysis:
        analysis = "The Analyst did not return a usable analysis."

    if not key_insights:
        evidence_gaps.append("The Analyst did not return structured key insights.")

    if not evidence_gaps:
        evidence_gaps = ["The Analyst did not identify specific evidence gaps."]

    execution_time = time.time() - start_time

    print("[Analyst] Analysis completed.", flush=True)
    print(f"[Analyst] Key insights extracted: {len(key_insights)}", flush=True)
    print(f"[Analyst] Evidence gaps extracted: {len(evidence_gaps)}", flush=True)
    print(f"[Analyst] Total execution time: {execution_time:.2f}s", flush=True)

    return {
        "analysis": analysis,
        "key_insights": key_insights,
        "evidence_gaps": evidence_gaps,
    }
