"""Researcher Agent: searches the web and extracts relevant research findings."""

import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse, unquote

from dotenv import load_dotenv
from langchain_core.runnables import RunnableConfig
from langchain_ollama import ChatOllama
from langchain_tavily import TavilySearch

from graph.state import ResearchState


load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")


def normalize_text(value: str) -> str:
    """Normalize text for duplicate detection."""
    value = unquote(str(value)).lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def get_source_identity(source: dict) -> str:
    """Identify duplicate sources using URL and title information."""
    url = source.get("url", "").lower()
    title = normalize_text(source.get("title", ""))

    # Recognize equivalent arXiv HTML and ar5iv versions.
    arxiv_match = re.search(r"(?:arxiv\.org|ar5iv\.labs\.arxiv\.org)/(?:html/)?(\d{4}\.\d{4,5})", url)

    if arxiv_match:
        return f"arxiv:{arxiv_match.group(1)}"

    if title:
        return f"title:{title}"

    parsed = urlparse(url)
    return f"url:{parsed.netloc}{parsed.path.rstrip('/')}"


_STOPWORDS = {
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "the", "and", "for", "with", "about", "from", "into", "onto", "over",
    "under", "between", "through", "during", "using", "based", "are", "was",
    "were", "been", "being", "have", "has", "had", "does", "did", "can",
    "could", "will", "would", "should", "may", "might", "must", "that",
    "this", "these", "those", "their", "there", "here", "more", "most",
    "some", "such", "than", "then", "also", "only", "very", "well",
    "research", "question", "latest", "recent", "current", "new",
    "developments", "applications", "limitations", "overview", "system",
    "systems", "real", "world", "impact", "trends", "explain", "analyze",
}

_SHORT_DOMAIN_TOKENS = {"ai", "ml", "dl", "rl", "ui", "ux", "os", "vr", "ar", "3d", "5g", "6g", "ev"}


def _extract_topic_keywords(question: str, research_plan: list[str] | None = None) -> set[str]:
    """Extract meaningful normalized topic keywords from the question and plan."""
    parts = [question]
    if research_plan:
        parts.extend(research_plan)
    tokens = normalize_text(" ".join(parts)).split()
    return {
        tok
        for tok in tokens
        if tok not in _STOPWORDS and (len(tok) >= 3 or tok in _SHORT_DOMAIN_TOKENS)
    }


def is_relevant_source(
    source: dict,
    question: str = "",
    research_plan: list[str] | None = None,
) -> bool:
    """Check whether a source is relevant to the research question or fallback SW terms."""
    title = normalize_text(source.get("title", ""))
    content = normalize_text(source.get("content", ""))
    combined = f"{title} {content}".strip()
    if not combined:
        return False

    # Preserve original 1-argument behavior for existing callers/tests.
    if not question.strip() and not research_plan:
        relevant_terms = [
            "software engineering",
            "software development",
            "software developer",
            "coding agent",
            "code generation",
            "code review",
            "automated testing",
            "software testing",
            "debugging",
            "programming",
            "code repository",
            "github",
            "multi agent",
            "multiagent",
            "large language model",
            "llm agent",
            "agentic",
            "devops",
            "software maintenance",
        ]
        return any(term in combined for term in relevant_terms)

    keywords = _extract_topic_keywords(question, research_plan)
    if not keywords:
        return True

    combined_tokens = set(combined.split())
    return any(kw in combined_tokens or kw in combined for kw in keywords)



def classify_source(source):
    """Classify sources using their actual hostname and title."""
    raw_url = str(source.get("url", "")).strip()
    title = str(source.get("title", "")).lower()

    parsed_url = urlparse(
        raw_url if "://" in raw_url else f"https://{raw_url}"
    )
    host = (parsed_url.hostname or "").lower().rstrip(".")

    def matches_domain(domain):
        return host == domain or host.endswith("." + domain)

    academic_domains = (
        "arxiv.org",
        "doi.org",
        "acm.org",
        "ieeexplore.ieee.org",
        "springer.com",
        "sciencedirect.com",
        "nature.com",
    )

    official_domains = (
        "docs.python.org",
        "developer.mozilla.org",
        "learn.microsoft.com",
        "cloud.google.com",
        "docs.github.com",
        "nist.gov",
        "openai.com",
    )

    possible_research_domains = (
        "researchgate.net",
        "ijcrt.org",
        "ijsci.com",
        "ijprems.com",
        "mantechpublications.com",
    )

    blog_domains = (
        "medium.com",
        "dev.to",
        "wordpress.com",
        "substack.com",
    )

    if any(matches_domain(domain) for domain in academic_domains):
        return "academic_or_research"

    if any(matches_domain(domain) for domain in official_domains):
        return "official_documentation"

    if any(
        matches_domain(domain)
        for domain in possible_research_domains
    ):
        return "possible_research"

    if any(matches_domain(domain) for domain in blog_domains):
        return "technical_blog"

    if "blog" in host.split("."):
        return "technical_blog"

    if any(term in title for term in (
        "research paper",
        "conference paper",
        "journal article",
        "preprint",
    )):
        return "possible_research"

    return "other_or_unverified"


def assess_source_quality(source):
    """Assign a preliminary quality label using source classification."""
    source_type = source.get("source_type", "other_or_unverified")

    quality_labels = {
        "academic_or_research": "potentially_reliable",
        "official_documentation": "potentially_reliable",
        "possible_research": "needs_review",
        "technical_blog": "needs_review",
        "other_or_unverified": "unverified",
    }

    return quality_labels.get(source_type, "unverified")


def _score_source_relevance(source, question="", research_plan=None):
    """Score topic keyword coverage from 0 to 100."""
    keywords = _extract_topic_keywords(question, research_plan)

    if not keywords:
        return 0

    combined = normalize_text(
        f"{source.get('title', '')} {source.get('content', '')}"
    )
    source_tokens = set(combined.split())
    matched = sum(
        1 for keyword in keywords
        if keyword in source_tokens or keyword in combined
    )

    return round((matched / len(keywords)) * 100)


def _score_source_credibility(source):
    """Estimate domain credibility; this does not verify peer review."""
    scores = {
        "academic_or_research": 90,
        "official_documentation": 85,
        "possible_research": 65,
        "technical_blog": 55,
        "other_or_unverified": 35,
    }
    return scores.get(source.get("source_type"), 35)


def _score_source_evidence(source):
    """Estimate evidence completeness from content availability."""
    content = str(source.get("content", "")).strip()

    if not content:
        return 0

    score = 30

    if len(content) >= 250:
        score += 20
    if len(content) >= 600:
        score += 15
    if len(content) >= 1200:
        score += 15
    if re.search(r"\d", content):
        score += 10
    if re.search(
        r"\b(methodology|experiment|results|findings|dataset|benchmark|evaluation)\b",
        content,
        re.IGNORECASE,
    ):
        score += 10

    return min(score, 100)


def score_source_quality(source, question="", research_plan=None):
    """Calculate transparent source-quality scores and a quality label."""
    relevance = _score_source_relevance(
        source, question, research_plan
    )
    credibility = _score_source_credibility(source)
    evidence = _score_source_evidence(source)

    overall = round(
        relevance * 0.40
        + credibility * 0.30
        + evidence * 0.30
    )

    label = (
        "high" if overall >= 75
        else "medium" if overall >= 50
        else "low"
    )

    return {
        "relevance_score": relevance,
        "credibility_score": credibility,
        "evidence_score": evidence,
        "quality_score": overall,
        "quality_label": label,
    }


def researcher_agent(
    state: ResearchState,
    config: RunnableConfig | None = None,
) -> dict:
    """Search the web and summarize relevant information."""

    start_time = time.perf_counter()
    question = state["research_question"]

    configurable = (config or {}).get("configurable", {})
    raw_depth = str(configurable.get("search_depth", "basic")).strip().lower()
    search_depth = raw_depth if raw_depth in {"basic", "advanced"} else "basic"
    max_queries = max(1, min(int(configurable.get("max_queries", 3)), 6))
    max_results_per_query = max(1, min(int(configurable.get("max_results_per_query", 5)), 10))
    max_sources = max(1, min(int(configurable.get("max_sources", 8)), 20))

    print("\n[Researcher] Starting Research Agent...", flush=True)

    # Step 1: Prepare search queries.
    queries = state.get("research_plan") or [question]
    queries = queries[:max_queries]

    print(f"[Researcher] Total search queries: {len(queries)}", flush=True)

    # Step 2: Initialize Tavily.
    search_tool = TavilySearch(
        max_results=max_results_per_query,
        topic="general",
        search_depth=search_depth,
    )

    sources = []
    seen_sources = set()
    seen_urls = set()

    # Step 3: Search the web.
    for index, query in enumerate(queries, start=1):
        search_start = time.perf_counter()

        print(
            f"\n[Researcher] Searching query {index}/{len(queries)}...",
            flush=True,
        )

        response = search_tool.invoke({"query": query})
        search_time = time.perf_counter() - search_start

        if response.get("error"):
            raise RuntimeError(str(response["error"]))

        results = response.get("results", [])

        for result in results:
            url = result.get("url", "").strip()

            if not url or url in seen_urls:
                continue

            seen_urls.add(url)

            source = {
                "title": result.get("title", "Untitled"),
                "url": url,
                "content": result.get("content", ""),
            }

            source["source_type"] = classify_source(source)
            source["source_quality"] = assess_source_quality(source)
            source.update(
                score_source_quality(
                    source,
                    question=question,
                    research_plan=queries,
                )
            )

            if not is_relevant_source(source, question=question, research_plan=queries):
                continue

            identity = get_source_identity(source)

            if identity in seen_sources:
                continue

            seen_sources.add(identity)
            sources.append(source)

        print(
            f"[Researcher] Query {index} completed in {search_time:.2f}s"
            f" | Raw results: {len(results)}"
            f" | Relevant unique sources: {len(sources)}",
            flush=True,
        )

    if not sources:
        message = (
            "No sufficiently relevant sources were found. "
            "Try a broader or more specific research question."
        )

        print(f"[Researcher] {message}", flush=True)

        return {
            "sources": [],
            "research_findings": [],
            "errors": [message],
        }

    # Step 4: Prepare a compact set of sources for Ollama.
    selected_sources = sources[:max_sources]
    excerpt_limit = 400 if search_depth == "basic" else 600

    source_text = "\n\n".join(
        f"Title: {source['title']}\n"
        f"URL: {source['url']}\n"
        f"Content: {source['content'][:excerpt_limit]}"
        for source in selected_sources
    )

    print(
        f"\n[Researcher] Prepared {len(selected_sources)} selected sources for Ollama.",
        flush=True,
    )

    # Step 5: Initialize Ollama.
    model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    keep_alive = os.getenv("OLLAMA_KEEP_ALIVE", "15m")
    default_predict = 500 if search_depth == "basic" else 700
    try:
        num_predict = max(100, int(os.getenv("OLLAMA_RESEARCHER_NUM_PREDICT", str(default_predict))))
    except ValueError:
        num_predict = default_predict

    llm = ChatOllama(
        model=model,
        base_url=base_url,
        temperature=0,
        num_predict=num_predict,
        keep_alive=keep_alive,
    )

    # Step 6: Generate focused research findings.
    prompt = f"""
You are a professional AI and Software Engineering Researcher.

Research question:
{question}

Web search sources:
{source_text}

STRICT RESEARCH INSTRUCTIONS:

1. Focus specifically on multi-agent AI systems in software development.
2. Discuss coding agents, code generation, code review, debugging,
   automated testing, DevOps, and software maintenance where supported.
3. Explain limitations such as coordination, reliability, code conflicts,
   security, evaluation, latency, and computational cost where supported.
4. Do not include unrelated applications such as healthcare or general
   business automation unless directly relevant to the research question.
5. Use only facts supported by the supplied sources.
6. Never invent statistics, experiments, quotations, or source details.
7. Distinguish research papers and preprints from general web articles
   when the source information makes this possible.
8. Cite the actual source URLs next to relevant claims.
9. If the sources do not provide enough evidence, explicitly say so.
10. Do not claim that a source is peer-reviewed unless verified.

Write structured Markdown with clear headings and concise explanations.
"""

    print(
        f"[Researcher] Sending information to Ollama ({model})...",
        flush=True,
    )

    llm_start = time.perf_counter()
    response = llm.invoke(prompt)
    llm_time = time.perf_counter() - llm_start

    findings = response.content

    total_time = time.perf_counter() - start_time

    print(f"\n[Researcher] Ollama completed in {llm_time:.2f}s", flush=True)
    print(f"[Researcher] Total execution time: {total_time:.2f}s", flush=True)
    print("[Researcher] Research Agent completed successfully.", flush=True)

    return {
        "sources": sources,
        "research_findings": [findings],
        "errors": [],
    }




