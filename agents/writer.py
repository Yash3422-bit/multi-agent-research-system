"""Writer Agent: generates a clean, evidence-aware research report."""

import re
import time
from pathlib import Path
from datetime import datetime

from graph.state import ResearchState


def _clean_text(value):
    """Convert input into clean Markdown text."""
    if value is None:
        return ""

    if isinstance(value, list):
        text = "\n\n".join(
            str(item).strip()
            for item in value
            if item is not None and str(item).strip()
        )
    else:
        text = str(value).strip()

    text = re.sub(
        r"^\s*```(?:markdown|md)?\s*\n",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\n```\s*$", "", text)

    return text.strip()


def _remove_sections(text, section_names):
    """Remove complete Markdown sections by heading name."""
    lines = text.splitlines()
    output = []
    skipping = False
    skipped_level = 0

    for line in lines:
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)

        if skipping:
            if heading and len(heading.group(1)) <= skipped_level:
                skipping = False
            else:
                continue

        if heading:
            level = len(heading.group(1))
            heading_name = heading.group(2).strip().lower()

            if heading_name in section_names:
                skipping = True
                skipped_level = level
                continue

        output.append(line)

    return "\n".join(output).strip()


def _prepare_findings(value):
    """Remove internal report sections and preserve findings content."""
    text = _clean_text(value)

    if not text:
        return "No research findings were returned by the Researcher Agent."

    lines = text.splitlines()

    # Remove the Researcher's outer document title.
    for index, line in enumerate(lines):
        if line.strip():
            if re.match(r"^#\s+", line):
                lines.pop(index)
            break

    text = "\n".join(lines)

    # Remove internal conclusion and references sections.
    text = _remove_sections(
        text,
        {"conclusion", "references", "bibliography"},
    )

    # Demote headings so they remain nested inside Research Findings.
    adjusted_lines = []

    for line in text.splitlines():
        heading = re.match(r"^(#{1,5})\s+(.+)$", line)

        if heading:
            line = "#" + line

        adjusted_lines.append(line)

    text = "\n".join(adjusted_lines)

    # Remove excessive blank lines.
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Normalize indentation and excessive blank lines.
    text = re.sub(r"(?m)^[ \t]+", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip() or "No usable research findings were available."


def _format_bullets(items, fallback):
    """Format items as clean Markdown bullets."""
    if isinstance(items, str):
        items = [items]

    cleaned = []

    for item in items:
        item = str(item).strip()

        if not item:
            continue

        item = re.sub(r"^[-*•]\s*", "", item)
        item = re.sub(r"^\d+[.)]\s*", "", item)

        cleaned.append(f"- {item}")

    return "\n".join(cleaned) if cleaned else f"- {fallback}"


def _plain_item(item):
    """Convert a Markdown list item into plain text."""
    text = str(item).strip()
    text = re.sub(r"^[-*•]\s*", "", text)
    text = re.sub(r"^\d+[.)]\s*", "", text)
    return text.rstrip(". ")


def _build_references(sources):
    """Build references with source classification and original indexes."""
    references = []

    for index, source in enumerate(sources, start=1):
        if not isinstance(source, dict):
            continue

        url = str(source.get("url", "")).strip()
        title = str(source.get("title", "Untitled source")).strip()
        source_type = str(
            source.get("source_type", "other_or_unverified")
        ).strip()
        source_quality = str(
            source.get("source_quality", "unverified")
        ).strip()

        if not url:
            continue

        title = title.replace("[", r"\\[").replace("]", r"\\]")

        references.append(
            f"[{index}] [{title}]({url}) - "
            f"Source type: `{source_type}` - "
            f"Source quality: `{source_quality}`"
        )

    return "\n".join(references), len(references)


def _validate_citations(report, sources):
    """Find citation numbers that do not match available source URLs."""
    valid_numbers = {
        index
        for index, source in enumerate(sources, start=1)
        if isinstance(source, dict) and str(source.get("url", "")).strip()
    }

    # Ignore the References section when checking inline citations.
    report_body = re.split(
        r"(?im)^##\s+8\.\s+References\s*$",
        report,
        maxsplit=1,
    )[0]

    citations = re.findall(r"\[(\d+)\]", report_body)
    cited_numbers = {int(number) for number in citations}

    invalid = sorted(cited_numbers - valid_numbers)
    unused = sorted(valid_numbers - cited_numbers)

    return {
        "valid_citations": sorted(cited_numbers & valid_numbers),
        "invalid_citations": invalid,
        "unused_references": unused,
    }


def _deduplicate_items(items):
    """Remove duplicate text entries while preserving their original order."""
    unique_items = []
    seen = set()

    for item in items:
        cleaned = re.sub(r"\s+", " ", str(item)).strip()
        key = cleaned.casefold()

        if cleaned and key not in seen:
            seen.add(key)
            unique_items.append(cleaned)

    return unique_items



def _is_complete_sentence(item):
    """Reject fragments that are unsuitable for evidence-gap reporting."""
    text = str(item).strip()
    return (
        len(text.split()) >= 3
        and text.endswith((".", "!", "?"))
    )


def writer_agent(state: ResearchState) -> dict:
    """Generate the final research report using Python only."""
    start_time = time.time()

    print("\n[Writer] Starting Improved Report Generator...", flush=True)

    raw_citation_warnings = state.get("citation_warnings", [])
    if raw_citation_warnings is None:
        citation_warnings = []
    elif isinstance(raw_citation_warnings, (list, tuple)):
        citation_warnings = list(raw_citation_warnings)
    else:
        citation_warnings = [raw_citation_warnings]
    citation_warnings = [
        str(warning).strip()
        for warning in citation_warnings
        if warning is not None and str(warning).strip()
    ]

    question = _clean_text(state.get("research_question")) or "Research Report"
    findings = _prepare_findings(state.get("research_findings"))
    analysis = _clean_text(state.get("analysis"))
    analysis = re.sub(r"(?m)^[ 	]+", "", analysis)

    insights = state.get("key_insights", [])
    evidence_gaps = state.get("evidence_gaps", [])
    sources = state.get("sources", [])

    if not isinstance(sources, list):
        sources = []

    if not isinstance(insights, list):
        insights = [insights] if insights else []

    if not isinstance(evidence_gaps, list):
        evidence_gaps = [evidence_gaps] if evidence_gaps else []

    insights = _deduplicate_items(insights)
    evidence_gaps = _deduplicate_items(evidence_gaps)
    evidence_gaps = [
        item for item in evidence_gaps
        if _is_complete_sentence(item)
    ]

    if not analysis:
        analysis = "No detailed analysis was returned by the Analyst Agent."

    if not insights:
        insights = ["No key insights were extracted."]

    if not evidence_gaps:
        evidence_gaps = ["No specific evidence gaps were identified."]

    # Build a concise summary from the Analyst's actual output.
    def lower_first_character(value):
        value = value.strip()
        if not value:
            return value
        return value[0].lower() + value[1:]

    executive_summary = (
        f"The research indicates that "
        f"{lower_first_character(_plain_item(insights[0])).rstrip('.')}."
    )

    if len(insights) > 1:
        executive_summary += (
            f" It also identifies that "
            f"{lower_first_character(_plain_item(insights[1])).rstrip('.')}."
        )

    executive_summary += (
        f" An important evidence limitation is that "
        f"{lower_first_character(_plain_item(evidence_gaps[0])).rstrip('.')}."
    )

    # Keep the conclusion focused on the limits of the available evidence.
    conclusion = (
        "The findings provide evidence relevant to the research question, "
        "but they should be interpreted within the limits of the sources "
        "collected. In particular, "
        f"{lower_first_character(_plain_item(evidence_gaps[0])).rstrip('.')}."
        " Further empirical evaluation would be needed to resolve this gap "
        "and support stronger conclusions."
    )

    references, reference_count = _build_references(sources)

    report = f"""# Research Report: {question}

## 1. Executive Summary

{executive_summary}

## 2. Research Question and Scope

**Research question:** {question}

This report presents the research findings, evidence-based analysis, key insights, and limitations identified during the research workflow. References use the original source numbering supplied to the Analyst Agent.

## 3. Research Findings

{findings}

## 4. Detailed Analysis

{analysis}

## 5. Key Insights

{_format_bullets(insights, "No key insights were extracted.")}

## 6. Evidence Gaps and Limitations

{_format_bullets(evidence_gaps, "No evidence gaps were identified.")}

## 7. Conclusion

{conclusion}

## 8. References

{references or "No source URLs were available."}

---

*Report generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}*
*References collected: {reference_count}*
"""

    output_dir = Path(__file__).resolve().parent.parent / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = output_dir / f"research_report_{timestamp}.md"

    citation_results = _validate_citations(report, sources)

    print("\n[Writer] Citation Validation:", flush=True)
    print(
        f"[Writer] Valid citations: {citation_results['valid_citations']}",
        flush=True,
    )
    print(
        f"[Writer] Invalid citations: {citation_results['invalid_citations']}",
        flush=True,
    )
    print(
        f"[Writer] Unused references: {citation_results['unused_references']}",
        flush=True,
    )

    report_path.write_text(report, encoding="utf-8")

    execution_time = time.time() - start_time

    print(f"[Writer] Report saved: {report_path}", flush=True)
    print(f"[Writer] Report length: {len(report)} characters", flush=True)
    print(f"[Writer] References collected: {reference_count}", flush=True)
    print(f"[Writer] Total execution time: {execution_time:.2f}s", flush=True)
    print("[Writer] Improved Report Generator completed successfully.", flush=True)

    return {
        "final_report": report,
        "errors": [],
        "citation_warnings": citation_warnings,
    }
