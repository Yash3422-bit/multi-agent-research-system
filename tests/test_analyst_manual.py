from agents.analyst import analyst_agent


def main():
    state = {
        "research_question": (
            "How are multi-agent AI systems being used in software "
            "development, and what are their main limitations?"
        ),
        "research_plan": [],
        "sources": [
            {
                "title": "Multi-Agent Systems for Software Engineering",
                "url": "https://example.com/software-engineering-agents",
                "content": (
                    "Multi-agent systems can support software engineering "
                    "through code generation, code review, automated testing, "
                    "and debugging. Coordinating multiple agents can introduce "
                    "communication overhead and inconsistent code changes."
                ),
            },
            {
                "title": "Challenges of AI Coding Agents",
                "url": "https://example.com/ai-coding-agent-challenges",
                "content": (
                    "AI coding agents can make incorrect code changes, "
                    "misinterpret requirements, and introduce security risks. "
                    "Human review and automated testing remain important."
                ),
            },
        ],
        "research_findings": [
            """
            Multi-agent AI systems are being explored in software development.

            Applications include:
            - Code generation
            - Code review
            - Automated testing
            - Debugging
            - Software maintenance

            Important limitations include:
            - Agent coordination problems
            - Incorrect code generation
            - Security vulnerabilities
            - Increased latency and computational cost
            - Difficulty evaluating real-world performance

            Human review and automated testing remain important
            for validating AI-generated code.
            """
        ],
        "analysis": "",
        "key_insights": [],
        "evidence_gaps": [],
        "final_report": "",
        "errors": [],
    }

    print("\nStarting Analyst Agent Manual Test...\n")

    result = analyst_agent(state)

    print("=" * 60)
    print("ANALYST AGENT RESULTS")
    print("=" * 60)

    print("\nANALYSIS:")
    print(result["analysis"])

    print("\nKEY INSIGHTS:")
    for insight in result["key_insights"]:
        print("-", insight)

    print("\nEVIDENCE GAPS:")
    for gap in result["evidence_gaps"]:
        print("-", gap)


if __name__ == "__main__":
    main()
