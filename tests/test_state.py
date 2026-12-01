from graph.state import ResearchState


def test_research_state_structure():
    state: ResearchState = {
        "research_question": "What is Agentic AI?",
        "research_plan": ["Definition", "Applications"],
        "sources": [{"title": "Example", "url": "https://example.com"}],
        "research_findings": ["Agentic AI can use tools."],
        "analysis": "",
        "key_insights": [],
        "evidence_gaps": [],
        "final_report": "",
        "errors": [],
    }

    assert state["research_question"] == "What is Agentic AI?"
    assert len(state["research_plan"]) == 2
    assert len(state["sources"]) == 1
    assert len(state["research_findings"]) == 1


def test_agents_can_update_shared_state():
    state: ResearchState = {
        "research_question": "What is Agentic AI?",
        "research_plan": [],
        "sources": [],
        "research_findings": [],
        "analysis": "",
        "key_insights": [],
        "evidence_gaps": [],
        "final_report": "",
        "errors": [],
    }

    state.update({
        "analysis": "Agentic AI uses tools to accomplish tasks.",
        "key_insights": ["Autonomous task execution"],
    })

    assert state["analysis"] != ""
    assert len(state["key_insights"]) == 1
