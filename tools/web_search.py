"""Tavily web search integration."""

from langchain_tavily import TavilySearch


def create_search_tool():
    """Create a Tavily search tool."""
    return TavilySearch(
        max_results=5,
        topic="general",
        search_depth="basic",
    )
