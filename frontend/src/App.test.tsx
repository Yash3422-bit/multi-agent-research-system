import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "@/App";
import { ThemeProvider } from "@/contexts/ThemeContext";

const SAMPLE_PROJECT = {
  research_id: "proj-1",
  status: "completed",
  research_question: "How do multi-agent systems improve testing?",
  research_context: null,
  research_depth: "basic",
  max_sources: 8,
  research_plan: ["Multi-agent testing"],
  sources: [
    {
      reference_number: 1,
      title: "ArXiv Multi-Agent Testing",
      url: "https://arxiv.org/abs/2601.0001",
      content: "Multi-agent testing improves coverage.",
      source_type: "academic_or_research",
      source_quality: "potentially_reliable",
    },
  ],
  research_findings: ["Agents coordinate test generation [1]."],
  analysis: "Evidence shows modular gains [1].",
  key_insights: ["Modular test roles help coverage [1]."],
  evidence_gaps: ["Long-term CI cost data is limited."],
  final_report: "# Research Report\n\n## 1. Executive Summary\n\nAgents help testing [1].\n\n## 8. References\n\n[1] [ArXiv](https://arxiv.org/abs/2601.0001)",
  errors: [],
  source_count: 1,
  has_report: true,
  created_at: "2026-12-01T10:00:00Z",
  started_at: "2026-12-01T10:00:01Z",
  completed_at: "2026-12-01T10:00:10Z",
  duration_seconds: 9.0,
};

describe("Frontend Application Features (Phases 4 & 5)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/auth/status")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({ auth_enabled: false, authenticated: true, configured: true }),
          };
        }
        if (url.includes("/ready")) {
          return { ok: true, status: 200, json: async () => ({ status: "ready", checks: {} }) };
        }
        if (url.includes("/dashboard/stats")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              total_projects: 1,
              completed_projects: 1,
              running_projects: 0,
              failed_projects: 0,
              total_sources_collected: 1,
              reports_generated: 1,
              recent_activity: [SAMPLE_PROJECT],
            }),
          };
        }
        if (url.includes("/sources")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({ research_id: "proj-1", sources: SAMPLE_PROJECT.sources, total: 1 }),
          };
        }
        if (url.includes("/analysis")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              research_id: "proj-1",
              analysis: SAMPLE_PROJECT.analysis,
              key_insights: SAMPLE_PROJECT.key_insights,
              evidence_gaps: SAMPLE_PROJECT.evidence_gaps,
              supporting_references: SAMPLE_PROJECT.sources,
            }),
          };
        }
        if (url.includes("/report")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              research_id: "proj-1",
              research_question: SAMPLE_PROJECT.research_question,
              final_report: SAMPLE_PROJECT.final_report,
              sources: SAMPLE_PROJECT.sources,
              created_at: SAMPLE_PROJECT.completed_at,
            }),
          };
        }
        if (url.includes("/research/proj-1")) {
          return { ok: true, status: 200, json: async () => SAMPLE_PROJECT };
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({ items: [SAMPLE_PROJECT], total: 1, limit: 50, offset: 0 }),
        };
      })
    );
  });

  function renderAt(path = "/") {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <ThemeProvider>
        <QueryClientProvider client={qc}>
          <MemoryRouter initialEntries={[path]}>
            <AppRoutes />
          </MemoryRouter>
        </QueryClientProvider>
      </ThemeProvider>
    );
  }

  it("renders dashboard stats from backend and toggles theme", async () => {
    renderAt("/");
    expect(await screen.findByText(SAMPLE_PROJECT.research_question)).toBeInTheDocument();
    expect(screen.getByText("Total Research Projects")).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: /switch to dark mode/i });
    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("research-platform-theme")).toBe("dark");
  });

  it("validates New Research form inputs before submission", async () => {
    renderAt("/new");
    const submitBtn = await screen.findByRole("button", { name: /start research/i });
    fireEvent.click(submitBtn);
    expect(
      await screen.findByText(/research question must be at least 5 characters/i)
    ).toBeInTheDocument();
  });

  it("renders sources with heuristic disclaimer and preserves citations in report", async () => {
    renderAt("/research/proj-1/sources");
    expect(await screen.findByText("ArXiv Multi-Agent Testing")).toBeInTheDocument();
    expect(screen.getByText(/heuristic domain assessments/i)).toBeInTheDocument();

    renderAt("/research/proj-1/report");
    await waitFor(() => {
      expect(screen.getByText(/Agents help testing \[1\]/i)).toBeInTheDocument();
    });
  });
});
