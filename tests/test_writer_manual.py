from agents.writer import writer_agent


def main():
    state = {
        "research_question": "What are the applications of Multi-Agent AI systems?",
        "research_plan": ["Applications", "Architecture"],
        "sources": [
            {
                "title": "Multi-Agent AI Systems Overview",
                "url": "https://example.com/multi-agent-ai",
            },
            {
                "title": "Multi-Agent AI Applications",
                "url": "https://example.com/applications",
            },
        ],
        "research_findings": [
            """
            Multi-Agent AI systems use multiple specialized agents
            to collaborate on complex tasks.

            Applications include software development, customer support,
            healthcare assistance, supply chain management and research.

            Different agents can perform research, analysis,
            planning and content generation.
            """
        ],
        "analysis": """
        Multi-Agent AI systems provide a modular approach to solving
        complex problems. Coordination, reliability and performance
        remain important challenges.
        """,
        "key_insights": [
            "Specialized agents can divide complex tasks.",
            "Agents can collaborate on research and analysis.",
            "Coordination and reliability require careful design.",
        ],
        "evidence_gaps": [
            "Real-world performance needs empirical validation.",
            "The reliability of multi-agent coordination needs further study.",
        ],
        "final_report": "",
        "errors": [],
    }

    print("\nStarting Writer Agent...\n")

    result = writer_agent(state)

    print("=" * 60)
    print("WRITER AGENT RESULTS")
    print("=" * 60)

    print("\nReport generated:", bool(result["final_report"]))
    print("Report length:", len(result["final_report"]), "characters")

    print("\nErrors:", result["errors"])

    print("\nReport Preview:")
    print("-" * 60)
    print(result["final_report"][:2000])

    print("\nCheck the outputs folder for your Markdown report.")


if __name__ == "__main__":
    main()
