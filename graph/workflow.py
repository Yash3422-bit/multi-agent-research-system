"""LangGraph workflow connecting all three research agents."""

from langgraph.graph import StateGraph, START, END

from graph.state import ResearchState
from agents.researcher import researcher_agent
from agents.analyst import analyst_agent
from agents.writer import writer_agent


def build_research_graph(checkpointer=None):
    """Build and compile the multi-agent research workflow."""

    workflow = StateGraph(ResearchState)

    # Register specialized agents as graph nodes
    workflow.add_node("researcher", researcher_agent)
    workflow.add_node("analyst", analyst_agent)
    workflow.add_node("writer", writer_agent)

    # Define execution order
    workflow.add_edge(START, "researcher")
    workflow.add_edge("researcher", "analyst")
    workflow.add_edge("analyst", "writer")
    workflow.add_edge("writer", END)

    # Compile the workflow
    return workflow.compile(checkpointer=checkpointer)
