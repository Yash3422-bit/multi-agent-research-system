"""Main entry point for the Multi-Agent Research System."""

import time
from graph.workflow import build_research_graph


def main():
    print("\n" + "=" * 60)
    print("MULTI-AGENT RESEARCH SYSTEM")
    print("=" * 60)

    question = input("\nEnter your research question: ").strip()

    if not question:
        print("Please enter a valid research question.")
        return

    initial_state = {
        "research_question": question,
        "research_plan": [
            (
                f"Multi-agent AI systems in software engineering: "
                f"AI coding agents, collaborative software development, "
                f"code generation and code review. Research question: {question}"
            ),
            (
                f"Real-world applications of multi-agent systems in software "
                f"development: automated testing, debugging, code generation, "
                f"DevOps and software maintenance. Research question: {question}"
            ),
            (
                f"Limitations of multi-agent AI systems in software engineering: "
                f"agent coordination, code conflicts, reliability, security, "
                f"evaluation, latency and computational cost. Research question: {question}"
            ),
        ],
        "sources": [],
        "research_findings": [],
        "analysis": "",
        "key_insights": [],
        "evidence_gaps": [],
        "final_report": "",
        "errors": [],
    }

    graph = build_research_graph()

    print("\nStarting research workflow...")
    print("-" * 60)

    start_time = time.perf_counter()
    final_state = initial_state.copy()

    try:
        for event in graph.stream(initial_state, stream_mode="updates"):
            for agent_name, updates in event.items():
                final_state.update(updates)

                elapsed = time.perf_counter() - start_time

                print(
                    f"\n[{elapsed:.1f}s] {agent_name.upper()} AGENT FINISHED",
                    flush=True,
                )

                if agent_name == "researcher":
                    print(
                        "Sources collected:",
                        len(updates.get("sources", [])),
                        flush=True,
                    )

                elif agent_name == "analyst":
                    print(
                        "Key insights:",
                        len(updates.get("key_insights", [])),
                        flush=True,
                    )
                    print(
                        "Evidence gaps:",
                        len(updates.get("evidence_gaps", [])),
                        flush=True,
                    )

                elif agent_name == "writer":
                    print("Final report generated.", flush=True)

    except Exception as error:
        print("\nWORKFLOW FAILED")
        print("Error:", str(error))
        return

    elapsed = time.perf_counter() - start_time

    print("\n" + "=" * 60)
    print("RESEARCH WORKFLOW COMPLETED")
    print("=" * 60)

    print("Total time:", round(elapsed, 2), "seconds")
    print("Sources:", len(final_state.get("sources", [])))
    print("Key insights:", len(final_state.get("key_insights", [])))
    print("Evidence gaps:", len(final_state.get("evidence_gaps", [])))

    if final_state.get("errors"):
        print("\nErrors:", final_state["errors"])

    if final_state.get("final_report"):
        print("\nFinal report generated successfully!")
        print("\nReport preview:\n")
        print(final_state["final_report"][:1500])
        print("\nCheck the outputs folder for the complete report.")
    else:
        print("\nNo final report was generated.")


if __name__ == "__main__":
    main()

