import { expect, test } from "@playwright/test";

interface MockProject {
  research_id: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled";
  research_question: string;
  research_context: string | null;
  research_depth: "basic" | "advanced";
  max_sources: number;
  research_plan: string[];
  sources: Array<{
    reference_number: number;
    title: string;
    url: string;
    content: string;
    source_type: string;
    source_quality: string;
  }>;
  research_findings: string[];
  analysis: string | null;
  key_insights: string[];
  evidence_gaps: string[];
  final_report: string | null;
  errors: string[];
  source_count: number;
  has_report: boolean;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
}

function buildCompletedProject(id: string, question: string): MockProject {
  return {
    research_id: id,
    status: "completed",
    research_question: question,
    research_context: "Focus on reproducible multi-agent systems",
    research_depth: "basic",
    max_sources: 5,
    research_plan: ["Multi-agent AI systems in software engineering", "Limitations and coordination"],
    sources: [
      {
        reference_number: 1,
        title: "Agentic Software Engineering Survey",
        url: "https://arxiv.org/abs/2601.1001",
        content: "Multi-agent workflows split coding, testing, and review across specialized roles.",
        source_type: "academic_or_research",
        source_quality: "potentially_reliable",
      },
      {
        reference_number: 2,
        title: "Engineering Notes on LLM Coordination",
        url: "https://example.com/coordination-notes",
        content: "Latency and merge conflicts remain top bottlenecks in multi-agent repositories.",
        source_type: "other_or_unverified",
        source_quality: "unverified",
      },
    ],
    research_findings: ["Role specialization improves task modularity [1]."],
    analysis:
      "Evidence highlights strong modularity gains [1] alongside operational bottlenecks [2].\n\n- **Coordination Overhead**: Multiple handoffs increase token cost and latency [2].",
    key_insights: [
      "**Human Oversight is Essential**: Approval gates prevent cascading errors [1].",
      "**Isolated Workspaces Help**: Branching reduces file conflicts [2].",
    ],
    evidence_gaps: [
      "- **Long-Horizon Reliability**: Limited empirical benchmarks over large codebases [1].",
    ],
    final_report: [
      `# Research Report: ${question}`,
      "",
      "## 1. Executive Summary",
      "",
      "Specialized agents help decompose software delivery [1], though coordination overhead persists [2].",
      "",
      "## 8. References",
      "",
      "[1] [Agentic Software Engineering Survey](https://arxiv.org/abs/2601.1001) - Source type: academic_or_research - Source quality: potentially_reliable",
      "[2] [Engineering Notes on LLM Coordination](https://example.com/coordination-notes) - Source type: other_or_unverified - Source quality: unverified",
    ].join("\n"),
    errors: [],
    source_count: 2,
    has_report: true,
    created_at: "2026-12-01T10:00:00Z",
    started_at: "2026-12-01T10:00:01Z",
    completed_at: "2026-12-01T10:00:15Z",
    duration_seconds: 14,
  };
}

test.describe("Multi-Agent Research Platform E2E", () => {
  test("completes full user journey across all 7 frontend pages", async ({ page }) => {
    const projects = new Map<string, MockProject>();
    const existingId = "e2e-existing-1";
    projects.set(
      existingId,
      buildCompletedProject(existingId, "Existing multi-agent architecture study")
    );

    const sseBody = [
      `event: connected\ndata: ${JSON.stringify({ research_id: "e2e-new-1", after_seq: 0 })}\n\n`,
      `id: 1\nevent: job_queued\ndata: ${JSON.stringify({
        research_id: "e2e-new-1",
        sequence_num: 1,
        event_type: "job_queued",
        agent_name: null,
        status: "pending",
        message: "Queued research job",
        payload: {},
        created_at: "2026-12-01T11:00:00Z",
      })}\n\n`,
      `id: 2\nevent: agent_started\ndata: ${JSON.stringify({
        research_id: "e2e-new-1",
        sequence_num: 2,
        event_type: "agent_started",
        agent_name: "researcher",
        status: "running",
        message: "Searching Tavily web sources",
        payload: {},
        created_at: "2026-12-01T11:00:01Z",
      })}\n\n`,
      `id: 3\nevent: agent_completed\ndata: ${JSON.stringify({
        research_id: "e2e-new-1",
        sequence_num: 3,
        event_type: "agent_completed",
        agent_name: "researcher",
        status: "running",
        message: "Collected 2 unique sources",
        payload: { source_count: 2 },
        created_at: "2026-12-01T11:00:05Z",
      })}\n\n`,
      `id: 4\nevent: workflow_completed\ndata: ${JSON.stringify({
        research_id: "e2e-new-1",
        sequence_num: 4,
        event_type: "workflow_completed",
        agent_name: null,
        status: "completed",
        message: "Research workflow completed successfully",
        payload: {},
        created_at: "2026-12-01T11:00:10Z",
      })}\n\n`,
    ].join("");

    await page.route("**/api/v1/**", async (route) => {
      const req = route.request();
      const url = new URL(req.url());
      const path = url.pathname;
      const method = req.method();

      if (path === "/api/v1/ready") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            status: "ready",
            checks: { database: "ok", ollama: "ok", ollama_model: "qwen2.5:3b", tavily: "ok" },
          }),
        });
      }

      if (path === "/api/v1/dashboard/stats") {
        const list = Array.from(projects.values());
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            total_projects: list.length,
            completed_projects: list.filter((p) => p.status === "completed").length,
            running_projects: list.filter((p) => p.status === "running").length,
            failed_projects: list.filter((p) => p.status === "failed").length,
            total_sources_collected: list.reduce((acc, p) => acc + p.source_count, 0),
            reports_generated: list.filter((p) => p.has_report).length,
            recent_activity: list.map((p) => ({
              research_id: p.research_id,
              status: p.status,
              research_question: p.research_question,
              source_count: p.source_count,
              has_report: p.has_report,
              created_at: p.created_at,
              duration_seconds: p.duration_seconds,
            })),
          }),
        });
      }

      if (path === "/api/v1/research" && method === "POST") {
        const body = req.postDataJSON() as { research_question: string };
        const created = buildCompletedProject("e2e-new-1", body.research_question);
        projects.set("e2e-new-1", created);
        return route.fulfill({
          status: 202,
          contentType: "application/json",
          body: JSON.stringify({ ...created, status: "pending", has_report: false }),
        });
      }

      if (path === "/api/v1/research" && method === "GET") {
        const q = (url.searchParams.get("search") ?? "").toLowerCase();
        const st = url.searchParams.get("status") ?? "";
        const filtered = Array.from(projects.values()).filter(
          (p) =>
            (!q || p.research_question.toLowerCase().includes(q)) && (!st || p.status === st)
        );
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            total: filtered.length,
            items: filtered.map((p) => ({
              research_id: p.research_id,
              status: p.status,
              research_question: p.research_question,
              source_count: p.source_count,
              has_report: p.has_report,
              created_at: p.created_at,
              duration_seconds: p.duration_seconds,
            })),
          }),
        });
      }

      const match = /^\/api\/v1\/research\/([^/]+)(?:\/(.+))?$/.exec(path);
      if (match) {
        const id = match[1];
        const sub = match[2] ?? "";
        const proj = projects.get(id);
        if (!proj) {
          return route.fulfill({
            status: 404,
            contentType: "application/json",
            body: JSON.stringify({ detail: "Not Found" }),
          });
        }

        if (method === "DELETE" && !sub) {
          projects.delete(id);
          return route.fulfill({ status: 204, body: "" });
        }

        if (!sub) {
          return route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify(proj),
          });
        }
        if (sub === "status") {
          return route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({
              research_id: id,
              status: proj.status,
              current_agent: "writer",
              progress_percent: 100,
              cancel_requested: false,
              error_detail: null,
              started_at: proj.started_at,
              completed_at: proj.completed_at,
              duration_seconds: proj.duration_seconds,
            }),
          });
        }
        if (sub === "events") {
          return route.fulfill({
            status: 200,
            headers: { "content-type": "text/event-stream; charset=utf-8" },
            body: sseBody,
          });
        }
        if (sub === "sources") {
          const typeFilter = url.searchParams.get("source_type") ?? "";
          const filtered = proj.sources.filter(
            (s) => !typeFilter || s.source_type === typeFilter
          );
          return route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({
              research_id: id,
              total: filtered.length,
              sources: filtered,
            }),
          });
        }
        if (sub === "analysis") {
          return route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({
              research_id: id,
              analysis: proj.analysis,
              key_insights: proj.key_insights,
              evidence_gaps: proj.evidence_gaps,
              supporting_references: proj.sources,
            }),
          });
        }
        if (sub === "report") {
          return route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({
              research_id: id,
              research_question: proj.research_question,
              final_report: proj.final_report,
              sources: proj.sources,
              created_at: proj.completed_at,
            }),
          });
        }
      }

      return route.fulfill({ status: 404, body: "{}" });
    });

    // 1. Dashboard & Theme Toggle
    await page.goto("/");
    await expect(page.getByText("Welcome to Multi-Agent Research Platform")).toBeVisible();
    await expect(page.getByText("Existing multi-agent architecture study")).toBeVisible();
    await page.getByRole("button", { name: /switch to dark mode/i }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.getByRole("button", { name: /switch to light mode/i }).click();

    // 2. New Research Validation + Submission
    await page.getByRole("link", { name: "New Research" }).first().click();
    await page.getByRole("button", { name: "Start Research" }).click();
    await expect(page.getByRole("alert")).toContainText("at least 5 characters");

    const question = "How do multi-agent AI tools coordinate code reviews?";
    await page.getByLabel(/Research Question/i).fill(question);
    await page.getByRole("button", { name: "Start Research" }).click();

    // 3. LiveWorkflowPage (SSE stream + progress + completion)
    await expect(page).toHaveURL(/\/research\/e2e-new-1$/);
    await expect(page.getByRole("heading", { name: question })).toBeVisible();
    await expect(page.getByText("100%")).toBeVisible();
    await expect(page.getByText("Collected 2 unique sources").first()).toBeVisible();

    // 4. SourcesPage (heuristic disclaimer & filter)
    await page.getByRole("link", { name: /Sources \(2\)/ }).click();
    await expect(page).toHaveURL(/\/research\/e2e-new-1\/sources$/);
    await expect(page.getByText(/heuristic domain assessments/i)).toBeVisible();
    await expect(page.getByText("Showing 2 source(s)")).toBeVisible();
    await page.getByLabel("Filter by source type").selectOption("academic_or_research");
    await expect(page.getByText("Showing 1 source(s)")).toBeVisible();

    // 5. AnalysisPage (Markdown rendered, no literal "**")
    await page.getByRole("link", { name: /Analysis & Insights/ }).click();
    await expect(page).toHaveURL(/\/research\/e2e-new-1\/analysis$/);
    await expect(page.locator("#detailed-analysis strong")).toContainText("Coordination Overhead");
    await expect(page.locator("#key-insights strong")).toContainText(["Human Oversight is Essential"]);
    await expect(page.locator("#evidence-gaps")).not.toContainText("**");

    // 6. ReportPage (headings, download link, separated [1] & [2] reference paragraphs)
    await page.getByRole("link", { name: /Report Ready/ }).click();
    await expect(page).toHaveURL(/\/research\/e2e-new-1\/report$/);
    await expect(page.getByRole("heading", { name: "1. Executive Summary" })).toBeVisible();
    const refParagraphs = page
      .locator("article p")
      .filter({ hasText: /^\[[12]\]/ });
    await expect(refParagraphs).toHaveCount(2);
    await expect(page.getByRole("link", { name: /Download \.md/i })).toHaveAttribute(
      "href",
      "/api/v1/research/e2e-new-1/report/download"
    );

    // 7. HistoryPage (search, cancel delete, confirm delete)
    await page.getByRole("link", { name: "Research History" }).click();
    await expect(page).toHaveURL(/\/history$/);
    await expect(page.getByRole("heading", { name: "Research History" })).toBeVisible();
    await expect(page.getByRole("link", { name: question })).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Existing multi-agent architecture study" })
    ).toBeVisible();

    await page.getByLabel("Search history").fill("Existing");
    await expect(page.getByRole("link", { name: question })).not.toBeVisible();
    await page.getByLabel("Search history").fill("");
    await expect(page.getByRole("link", { name: question })).toBeVisible();

    await page.getByRole("button", { name: `Delete ${question}` }).click();
    await page.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByRole("link", { name: question })).toBeVisible();

    await page.getByRole("button", { name: `Delete ${question}` }).click();
    await page.getByRole("button", { name: "Confirm" }).click();
    await expect(page.getByRole("link", { name: question })).not.toBeVisible();
  });

  test("handles active job cancellation on LiveWorkflowPage", async ({ page }) => {
    let cancelRequested = false;

    await page.route("**/api/v1/**", async (route) => {
      const req = route.request();
      const path = new URL(req.url()).pathname;

      if (path === "/api/v1/ready") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ status: "ready", checks: { database: "ok" } }),
        });
      }
      if (path === "/api/v1/research/e2e-running") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            research_id: "e2e-running",
            status: "running",
            research_question: "Active cancel test question?",
            research_context: null,
            research_depth: "basic",
            max_sources: 5,
            research_plan: ["Active query"],
            sources: [],
            research_findings: [],
            analysis: null,
            key_insights: [],
            evidence_gaps: [],
            final_report: null,
            errors: [],
            source_count: 0,
            has_report: false,
            created_at: "2026-12-01T12:00:00Z",
            started_at: "2026-12-01T12:00:01Z",
            completed_at: null,
            duration_seconds: null,
          }),
        });
      }
      if (path === "/api/v1/research/e2e-running/status") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            research_id: "e2e-running",
            status: "running",
            current_agent: "researcher",
            progress_percent: 25,
            cancel_requested: cancelRequested,
            error_detail: null,
            started_at: "2026-12-01T12:00:01Z",
            completed_at: null,
            duration_seconds: null,
          }),
        });
      }
      if (path === "/api/v1/research/e2e-running/cancel" && req.method() === "POST") {
        cancelRequested = true;
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            research_id: "e2e-running",
            status: "running",
            cancel_requested: true,
            message: "Cancellation requested",
          }),
        });
      }
      if (path === "/api/v1/research/e2e-running/events") {
        return route.fulfill({
          status: 200,
          headers: { "content-type": "text/event-stream; charset=utf-8" },
          body: `event: connected\ndata: ${JSON.stringify({ research_id: "e2e-running", after_seq: 0 })}\n\nid: 1\nevent: agent_started\ndata: ${JSON.stringify({
            research_id: "e2e-running",
            sequence_num: 1,
            event_type: "agent_started",
            agent_name: "researcher",
            status: "running",
            message: "Executing web queries",
            payload: {},
            created_at: "2026-12-01T12:00:02Z",
          })}\n\n`,
        });
      }
      return route.fulfill({ status: 404, body: "{}" });
    });

    await page.goto("/research/e2e-running");
    await expect(page.getByText("Executing web queries").first()).toBeVisible();
    const cancelBtn = page.getByRole("button", { name: /Cancel Job/i });
    await expect(cancelBtn).toBeVisible();
    await cancelBtn.click();
    await expect(page.getByRole("button", { name: /Cancelling\.\.\./i })).toBeDisabled();
  });

  test("enforces login gate and logout when workspace authentication is enabled", async ({ page }) => {
    let authenticated = false;

    await page.route("**/api/v1/**", async (route) => {
      const req = route.request();
      const path = new URL(req.url()).pathname;

      if (path === "/api/v1/auth/status") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ auth_enabled: true, authenticated, configured: true }),
        });
      }
      if (path === "/api/v1/auth/login" && req.method() === "POST") {
        const body = req.postDataJSON() as { access_key?: string };
        if (body.access_key === "e2e-passcode-99") {
          authenticated = true;
          return route.fulfill({
            status: 200,
            contentType: "application/json",
            body: JSON.stringify({ auth_enabled: true, authenticated: true, configured: true }),
          });
        }
        return route.fulfill({
          status: 401,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Invalid access key." }),
        });
      }
      if (path === "/api/v1/auth/logout" && req.method() === "POST") {
        authenticated = false;
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ auth_enabled: true, authenticated: false, configured: true }),
        });
      }
      if (!authenticated) {
        return route.fulfill({
          status: 401,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Authentication required." }),
        });
      }
      if (path === "/api/v1/ready") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ status: "ready", checks: { database: "ok" } }),
        });
      }
      if (path === "/api/v1/dashboard/stats") {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            total_projects: 0,
            completed_projects: 0,
            running_projects: 0,
            failed_projects: 0,
            total_sources_collected: 0,
            reports_generated: 0,
            recent_activity: [],
          }),
        });
      }
      return route.fulfill({ status: 404, body: "{}" });
    });

    await page.goto("/");
    await expect(page.getByText("Workspace Authentication Required")).toBeVisible();

    await page.getByLabel("Access Key").fill("bad-pass");
    await page.getByRole("button", { name: "Sign In" }).click();
    await expect(page.getByRole("alert")).toContainText("Invalid access key.");

    await page.getByLabel("Access Key").fill("e2e-passcode-99");
    await page.getByRole("button", { name: "Sign In" }).click();
    await expect(page.getByText("Welcome to Multi-Agent Research Platform")).toBeVisible();

    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByText("Workspace Authentication Required")).toBeVisible();
  });
});
