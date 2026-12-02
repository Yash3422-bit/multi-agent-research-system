"""Backward-compatibility and configuration tests for agents/researcher.py and graph/workflow.py."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from agents.researcher import is_relevant_source, researcher_agent, score_source_quality
from graph.workflow import build_research_graph


def test_is_relevant_source_preserves_one_arg_sw_behavior():
    sw_source = {
        "title": "Multi-Agent Coding Agents for Automated Testing",
        "content": "Multi agent systems assist software engineering and debugging.",
    }
    unrelated = {
        "title": "Homemade Pasta Recipe",
        "content": "Boil salted water and cook fresh noodles.",
    }

    assert is_relevant_source(sw_source) is True
    assert is_relevant_source(unrelated) is False


def test_is_relevant_source_supports_general_topics():
    healthcare_source = {
        "title": "Generative AI in Clinical Diagnostics",
        "content": "Hospitals are evaluating generative AI models for radiology triage.",
    }
    unrelated = {
        "title": "Gardening Tips for Spring",
        "content": "Plant tomatoes after the last frost.",
    }

    question = "Research Generative AI in healthcare diagnostics"
    assert is_relevant_source(healthcare_source, question=question) is True
    assert is_relevant_source(unrelated, question=question) is False


def test_researcher_agent_supports_default_and_configurable_execution():
    state = {
        "research_question": "What is Quantum Computing?",
        "research_plan": ["Quantum computing error correction", "Quantum hardware 2026"],
        "sources": [],
        "research_findings": [],
        "analysis": "",
        "key_insights": [],
        "evidence_gaps": [],
        "final_report": "",
        "errors": [],
    }

    fake_tavily_instance = MagicMock()
    fake_tavily_instance.invoke.return_value = {
        "results": [
            {
                "title": "Quantum Error Correction Advances",
                "url": "https://arxiv.org/abs/2601.0010",
                "content": "Quantum computing error correction achieved lower logical error rates.",
            },
            {
                "title": "Quantum Hardware Roadmap",
                "url": "https://nature.com/articles/quantum-hw",
                "content": "Superconducting quantum processors scale qubit counts.",
            },
            {
                "title": "Cloud Quantum Overview",
                "url": "https://learn.microsoft.com/quantum",
                "content": "Quantum algorithms and fault-tolerant systems overview.",
            },
        ]
    }

    fake_llm_instance = MagicMock()
    fake_llm_instance.invoke.return_value = SimpleNamespace(
        content="### Findings\nQuantum error correction improved [https://arxiv.org/abs/2601.0010]."
    )

    with patch("agents.researcher.TavilySearch", return_value=fake_tavily_instance) as tavily_cls:
        with patch("agents.researcher.ChatOllama", return_value=fake_llm_instance):
            default_res = researcher_agent(state)

    tavily_cls.assert_called_once_with(max_results=5, topic="general", search_depth="basic")
    assert len(default_res["sources"]) == 3
    assert default_res["sources"][0]["source_type"] == "academic_or_research"
    assert default_res["sources"][0]["source_quality"] == "potentially_reliable"
    assert len(default_res["research_findings"]) == 1

    with patch("agents.researcher.TavilySearch", return_value=fake_tavily_instance) as tavily_cls:
        with patch("agents.researcher.ChatOllama", return_value=fake_llm_instance):
            custom_res = researcher_agent(
                state,
                config={
                    "configurable": {
                        "search_depth": "advanced",
                        "max_results_per_query": 3,
                        "max_sources": 2,
                    }
                },
            )

    tavily_cls.assert_called_once_with(max_results=3, topic="general", search_depth="advanced")
    prompt_arg = fake_llm_instance.invoke.call_args[0][0]
    assert "https://learn.microsoft.com/quantum" not in prompt_arg
    assert len(custom_res["research_findings"]) == 1


def test_build_research_graph_zero_args_compatibility():
    graph = build_research_graph()
    assert set(graph.nodes.keys()) >= {"researcher", "analyst", "writer"}


def test_langgraph_propagates_analyst_citation_warnings_to_writer(monkeypatch):
    from graph import workflow as workflow_module

    warnings = [
        "Invalid citation [3] in Analyst output; no matching source exists."
    ]
    writer_received_state = {}

    def fake_researcher(state):
        return {
            "research_findings": ["Coordination requires careful design."],
            "sources": [
                {"title": "Source 1", "url": "https://example.com/1"}
            ],
        }

    def fake_analyst(state):
        return {
            "analysis": "The evidence has limitations.",
            "key_insights": ["Coordination requires careful design."],
            "evidence_gaps": ["More benchmarks are needed."],
            "citation_warnings": warnings,
        }

    def fake_writer(state):
        writer_received_state.update(state)
        return {
            "final_report": "Research report generated.",
            "errors": [],
            "citation_warnings": state.get("citation_warnings", []),
        }

    monkeypatch.setattr(workflow_module, "researcher_agent", fake_researcher)
    monkeypatch.setattr(workflow_module, "analyst_agent", fake_analyst)
    monkeypatch.setattr(workflow_module, "writer_agent", fake_writer)

    graph = workflow_module.build_research_graph()

    result = graph.invoke({
        "research_question": "How reliable are multi-agent systems?",
        "research_plan": ["Evaluate system reliability"],
    })

    assert writer_received_state["citation_warnings"] == warnings
    assert result["citation_warnings"] == warnings
    assert result["final_report"] == "Research report generated."




def test_source_quality_scores_are_bounded():
    source = {
        "title": "Quantum Computing Error Correction",
        "content": (
            "The experiment evaluated quantum error correction in 2026. "
            "Results showed improved performance using a benchmark dataset. "
            + ("Additional methodology and evaluation details. " * 30)
        ),
        "source_type": "academic_or_research",
    }

    scores = score_source_quality(
        source,
        question="Quantum computing error correction",
    )

    assert scores["relevance_score"] == 100
    assert scores["credibility_score"] == 90
    assert scores["evidence_score"] == 100
    assert 0 <= scores["quality_score"] <= 100
    assert scores["quality_label"] == "high"


def test_source_quality_handles_empty_evidence():
    source = {
        "title": "Unverified source",
        "content": "",
        "source_type": "other_or_unverified",
    }

    scores = score_source_quality(
        source,
        question="Quantum computing",
    )

    assert scores["relevance_score"] == 0
    assert scores["credibility_score"] == 35
    assert scores["evidence_score"] == 0
    assert scores["quality_label"] == "low"


def test_source_quality_credibility_uses_source_classification():
    source = {
        "title": "Official documentation",
        "content": "Quantum computing documentation and examples.",
        "source_type": "official_documentation",
    }

    scores = score_source_quality(
        source,
        question="Quantum computing",
    )

    assert scores["credibility_score"] == 85


def test_researcher_attaches_quality_scores_to_sources():
    state = {
        "research_question": "What is Quantum Computing?",
        "research_plan": ["Quantum computing error correction"],
        "sources": [],
        "research_findings": [],
        "analysis": "",
        "key_insights": [],
        "evidence_gaps": [],
        "final_report": "",
        "errors": [],
    }

    fake_tavily = MagicMock()
    fake_tavily.invoke.return_value = {
        "results": [
            {
                "title": "Quantum Error Correction Advances",
                "url": "https://arxiv.org/abs/2601.0010",
                "content": (
                    "Quantum computing error correction experiments "
                    "reported improved results in 2026. "
                    + ("Benchmark evaluation and methodology details. " * 20)
                ),
            }
        ]
    }

    fake_llm = MagicMock()
    fake_llm.invoke.return_value = SimpleNamespace(
        content="Quantum error correction findings."
    )

    with patch("agents.researcher.TavilySearch", return_value=fake_tavily):
        with patch("agents.researcher.ChatOllama", return_value=fake_llm):
            result = researcher_agent(state)

    source = result["sources"][0]

    assert source["source_quality"] == "potentially_reliable"
    assert source["source_type"] == "academic_or_research"
    assert source["relevance_score"] >= 0
    assert source["credibility_score"] == 90
    assert source["evidence_score"] > 0
    assert 0 <= source["quality_score"] <= 100
    assert source["quality_label"] in {"high", "medium", "low"}


def test_source_quality_uses_expected_weighted_formula(monkeypatch):
    monkeypatch.setattr(
        "agents.researcher._score_source_relevance",
        lambda *args, **kwargs: 80,
    )
    monkeypatch.setattr(
        "agents.researcher._score_source_credibility",
        lambda source: 60,
    )
    monkeypatch.setattr(
        "agents.researcher._score_source_evidence",
        lambda source: 40,
    )

    scores = score_source_quality({"title": "Test source"})

    assert scores["quality_score"] == 62
    assert scores["quality_label"] == "medium"


def test_source_quality_label_thresholds(monkeypatch):
    for expected_score, expected_label in [
        (75, "high"),
        (50, "medium"),
        (49, "low"),
    ]:
        monkeypatch.setattr(
            "agents.researcher._score_source_relevance",
            lambda source, *args, score=expected_score, **kwargs: score,
        )
        monkeypatch.setattr(
            "agents.researcher._score_source_credibility",
            lambda source, score=expected_score: score,
        )
        monkeypatch.setattr(
            "agents.researcher._score_source_evidence",
            lambda source, score=expected_score: score,
        )

        scores = score_source_quality({"title": "Test source"})

        assert scores["quality_score"] == expected_score
        assert scores["quality_label"] == expected_label


def test_researcher_prompt_stays_general_for_any_topic():
    from types import SimpleNamespace
    from unittest.mock import MagicMock, patch

    from agents.researcher import researcher_agent

    fake_tavily = MagicMock()
    fake_tavily.invoke.return_value = {
        "results": [
            {
                "title": "Solid-State EV Battery Advances",
                "url": "https://example.com/ev-batteries",
                "content": "Solid-state electrolytes improve energy density and safety in EVs.",
            }
        ]
    }
    captured_prompts = []

    def fake_invoke(prompt):
        captured_prompts.append(prompt)
        return SimpleNamespace(content="Solid-state batteries improve EV range and safety.")

    fake_llm = SimpleNamespace(invoke=fake_invoke)

    with patch("agents.researcher.TavilySearch", return_value=fake_tavily):
        with patch("agents.researcher.ChatOllama", return_value=fake_llm):
            researcher_agent(
                {
                    "research_question": "How do solid-state batteries improve electric vehicles?",
                    "research_plan": ["solid-state batteries electric vehicles"],
                }
            )

    assert len(captured_prompts) == 1
    assert "solid-state batteries" in captured_prompts[0].lower()
    assert "multi-agent ai systems in software development" not in captured_prompts[0].lower()
