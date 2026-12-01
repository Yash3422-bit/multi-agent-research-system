from agents.researcher import researcher_agent


def main():
    state = {
        "research_question": "What are the latest applications of Multi-Agent AI systems?",
        "research_plan": [
            "Multi-Agent AI system applications",
            "Multi-Agent AI architecture and collaboration",
        ],
        "sources": [],
        "research_findings": [],
        "analysis": "",
        "key_insights": [],
        "evidence_gaps": [],
        "final_report": "",
        "errors": [],
    }

    print("\nStarting Researcher Agent...\n")

    result = researcher_agent(state)

    print("=" * 60)
    print("RESEARCHER AGENT RESULTS")
    print("=" * 60)

    print("\nSources collected:", len(result["sources"]))

    for index, source in enumerate(result["sources"], start=1):
        print(f"\n{index}. {source['title']}")
        print("URL:", source["url"])

    print("\nResearch Findings:")
    print("-" * 60)
    print(result["research_findings"][0])

    print("\nErrors:", result["errors"])


if __name__ == "__main__":
    main()
