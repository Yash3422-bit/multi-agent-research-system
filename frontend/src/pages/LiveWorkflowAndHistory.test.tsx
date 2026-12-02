import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { HistoryPage } from "@/pages/HistoryPage";
import { LiveWorkflowPage } from "@/pages/LiveWorkflowPage";

class MockEventSource {
  static instances: MockEventSource[] = [];
  readonly url: string;
  onopen: ((ev: Event) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;
  private listeners = new Map<string, Array<(ev: MessageEvent<string>) => void>>();
  closed = false;

  constructor(url: string) {
    this.url = url;
    MockEventSource.instances.push(this);
  }

  addEventListener(type: string, callback: (ev: MessageEvent<string>) => void) {
    const existing = this.listeners.get(type) ?? [];
    existing.push(callback);
    this.listeners.set(type, existing);
  }

  close() {
    this.closed = true;
  }

  emitOpen() {
    this.onopen?.(new Event("open"));
  }

  emitNamed(type: string, payload: unknown) {
    const msg = { data: JSON.stringify(payload) } as MessageEvent<string>;
    for (const cb of this.listeners.get(type) ?? []) {
      cb(msg);
    }
  }
}

function renderWithQuery(initialEntry: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route path="/research/:id" element={<LiveWorkflowPage />} />
            <Route path="/history" element={<HistoryPage />} />
          </Routes>
        </MemoryRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("LiveWorkflowPage and HistoryPage", () => {
  beforeEach(() => {
    MockEventSource.instances = [];
    vi.stubGlobal("EventSource", MockEventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("streams SSE workflow events, updates stage details, and dispatches Cancel Job", async () => {
    let cancelCalled = false;
    let cancelRequested = false;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";

        if (url.endsWith("/api/v1/research/proj-live")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              research_id: "proj-live",
              status: "running",
              research_question: "Live SSE test research question?",
              research_context: null,
              research_depth: "basic",
              max_sources: 5,
              research_plan: ["Query A", "Query B"],
              sources: [],
              research_findings: [],
              analysis: null,
              key_insights: [],
              evidence_gaps: [],
              final_report: null,
              errors: [],
              source_count: 0,
              has_report: false,
              created_at: "2026-12-01T10:00:00Z",
              started_at: "2026-12-01T10:00:01Z",
              completed_at: null,
              duration_seconds: null,
            }),
          };
        }

        if (url.endsWith("/api/v1/research/proj-live/status")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              research_id: "proj-live",
              status: "running",
              current_agent: "analyst",
              progress_percent: 45,
              cancel_requested: cancelRequested,
              error_detail: null,
              started_at: "2026-12-01T10:00:01Z",
              completed_at: null,
              duration_seconds: null,
            }),
          };
        }

        if (url.endsWith("/api/v1/research/proj-live/cancel") && method === "POST") {
          cancelCalled = true;
          cancelRequested = true;
          return {
            ok: true,
            status: 200,
            json: async () => ({
              research_id: "proj-live",
              status: "running",
              cancel_requested: true,
              message: "Cancellation requested",
            }),
          };
        }

        return { ok: false, status: 404, json: async () => ({ detail: "Not Found" }) };
      })
    );

    renderWithQuery("/research/proj-live");

    await waitFor(() => {
      expect(screen.getByText("Live SSE test research question?")).toBeInTheDocument();
      expect(screen.getByText("45%")).toBeInTheDocument();
      expect(MockEventSource.instances.some((s) => !s.closed)).toBe(true);
    });

    const source = MockEventSource.instances.filter((s) => !s.closed).at(-1)!;
    act(() => {
      source.emitOpen();
      source.emitNamed("connected", { research_id: "proj-live", after_seq: 0 });
      source.emitNamed("job_queued", {
        research_id: "proj-live",
        sequence_num: 1,
        event_type: "job_queued",
        agent_name: null,
        status: "pending",
        message: "Queued research job",
        payload: {},
        created_at: "2026-12-01T10:00:00Z",
      });
      source.emitNamed("agent_started", {
        research_id: "proj-live",
        sequence_num: 2,
        event_type: "agent_started",
        agent_name: "researcher",
        status: "running",
        message: "Searching Tavily sources",
        payload: {},
        created_at: "2026-12-01T10:00:02Z",
      });
      source.emitNamed("agent_completed", {
        research_id: "proj-live",
        sequence_num: 3,
        event_type: "agent_completed",
        agent_name: "researcher",
        status: "running",
        message: "Collected 6 unique sources",
        payload: { source_count: 6 },
        created_at: "2026-12-01T10:00:12Z",
      });
      source.emitNamed("agent_started", {
        research_id: "proj-live",
        sequence_num: 4,
        event_type: "agent_started",
        agent_name: "analyst",
        status: "running",
        message: "Synthesizing key insights",
        payload: {},
        created_at: "2026-12-01T10:00:13Z",
      });
    });

    await waitFor(() => {
      expect(screen.getByText("Live SSE connected")).toBeInTheDocument();
      expect(screen.getAllByText("Collected 6 unique sources")).toHaveLength(2);
      expect(screen.getAllByText("Synthesizing key insights")).toHaveLength(2);
      expect(screen.getByText("10.0s")).toBeInTheDocument();
      expect(screen.getByText("#4")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Cancel Job/i }));

    await waitFor(() => {
      expect(cancelCalled).toBe(true);
      expect(screen.getByRole("button", { name: /Cancelling\.\.\./i })).toBeDisabled();
    });
  });

  it("renders terminal failure alert when project fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/research/proj-fail")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              research_id: "proj-fail",
              status: "failed",
              research_question: "Failed run question?",
              research_context: null,
              research_depth: "basic",
              max_sources: 5,
              research_plan: ["Query fail"],
              sources: [],
              research_findings: [],
              analysis: null,
              key_insights: [],
              evidence_gaps: [],
              final_report: null,
              errors: ["Ollama connection refused"],
              source_count: 0,
              has_report: false,
              created_at: "2026-12-01T10:00:00Z",
              started_at: "2026-12-01T10:00:01Z",
              completed_at: "2026-12-01T10:00:03Z",
              duration_seconds: 2,
            }),
          };
        }
        if (url.endsWith("/api/v1/research/proj-fail/status")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              research_id: "proj-fail",
              status: "failed",
              current_agent: "researcher",
              progress_percent: 20,
              cancel_requested: false,
              error_detail: "Ollama connection refused",
              started_at: "2026-12-01T10:00:01Z",
              completed_at: "2026-12-01T10:00:03Z",
              duration_seconds: 2,
            }),
          };
        }
        return { ok: false, status: 404, json: async () => ({ detail: "Not Found" }) };
      })
    );

    renderWithQuery("/research/proj-fail");

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Ollama connection refused");
    });
  });

  it("supports search, status filter, sort, and confirmed deletion on HistoryPage", async () => {
    const requestedUrls: string[] = [];
    let items = [
      {
        research_id: "proj-1",
        status: "completed",
        research_question: "Multi-agent CI evaluation",
        source_count: 8,
        has_report: true,
        created_at: "2026-12-01T10:00:00Z",
        duration_seconds: 42,
      },
      {
        research_id: "proj-2",
        status: "failed",
        research_question: "Legacy vector benchmarks",
        source_count: 2,
        has_report: false,
        created_at: "2026-11-30T10:00:00Z",
        duration_seconds: 12,
      },
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        requestedUrls.push(`${method} ${url}`);

        if (method === "DELETE" && url.endsWith("/api/v1/research/proj-2")) {
          items = items.filter((it) => it.research_id !== "proj-2");
          return { ok: true, status: 204, text: async () => "" };
        }

        if (url.includes("/api/v1/research?")) {
          const parsed = new URL(url, "http://localhost");
          const q = (parsed.searchParams.get("search") ?? "").toLowerCase();
          const st = parsed.searchParams.get("status") ?? "";
          const filtered = items.filter(
            (it) =>
              (!q || it.research_question.toLowerCase().includes(q)) &&
              (!st || it.status === st)
          );
          return {
            ok: true,
            status: 200,
            json: async () => ({ total: filtered.length, items: filtered }),
          };
        }

        return { ok: false, status: 404, json: async () => ({ detail: "Not Found" }) };
      })
    );

    renderWithQuery("/history");

    await waitFor(() => {
      expect(screen.getByText("Multi-agent CI evaluation")).toBeInTheDocument();
      expect(screen.getByText("Legacy vector benchmarks")).toBeInTheDocument();
    });

    // Test Delete -> Cancel first (must NOT delete)
    fireEvent.click(screen.getByRole("button", { name: "Delete Legacy vector benchmarks" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(requestedUrls.some((entry) => entry.startsWith("DELETE"))).toBe(false);

    // Test Delete -> Confirm
    fireEvent.click(screen.getByRole("button", { name: "Delete Legacy vector benchmarks" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));

    await waitFor(() => {
      expect(requestedUrls.some((entry) => entry.includes("DELETE") && entry.includes("proj-2"))).toBe(true);
      expect(screen.queryByText("Legacy vector benchmarks")).not.toBeInTheDocument();
    });

    // Test Search, Status, and Sort filters
    fireEvent.change(screen.getByLabelText("Search history"), {
      target: { value: "Multi-agent" },
    });
    fireEvent.change(screen.getByLabelText("Filter by status"), {
      target: { value: "completed" },
    });
    fireEvent.change(screen.getByLabelText("Sort by date"), {
      target: { value: "oldest" },
    });

    await waitFor(() => {
      expect(
        requestedUrls.some(
          (entry) =>
            entry.includes("search=Multi-agent") &&
            entry.includes("status=completed") &&
            entry.includes("sort=oldest")
        )
      ).toBe(true);
    });
  });
});
