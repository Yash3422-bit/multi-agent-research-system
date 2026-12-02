import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "@/App";
import { ThemeProvider } from "@/contexts/ThemeContext";

describe("Workspace AuthGate", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("blocks protected pages until valid access key is submitted and supports sign out", async () => {
    let authenticated = false;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";

        if (url.endsWith("/api/v1/auth/status")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              auth_enabled: true,
              authenticated,
              configured: true,
            }),
          };
        }

        if (url.endsWith("/api/v1/auth/login") && method === "POST") {
          const parsed = JSON.parse(String(init?.body ?? "{}")) as { access_key?: string };
          if (parsed.access_key === "valid-secret-123") {
            authenticated = true;
            return {
              ok: true,
              status: 200,
              json: async () => ({ auth_enabled: true, authenticated: true, configured: true }),
            };
          }
          return {
            ok: false,
            status: 401,
            json: async () => ({ detail: "Invalid access key." }),
          };
        }

        if (url.endsWith("/api/v1/auth/logout") && method === "POST") {
          authenticated = false;
          return {
            ok: true,
            status: 200,
            json: async () => ({ auth_enabled: true, authenticated: false, configured: true }),
          };
        }

        if (!authenticated) {
          return { ok: false, status: 401, json: async () => ({ detail: "Authentication required." }) };
        }

        if (url.endsWith("/api/v1/ready")) {
          return { ok: true, status: 200, json: async () => ({ status: "ready", checks: {} }) };
        }

        if (url.endsWith("/api/v1/dashboard/stats")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              total_projects: 0,
              completed_projects: 0,
              running_projects: 0,
              failed_projects: 0,
              total_sources_collected: 0,
              reports_generated: 0,
              recent_activity: [],
            }),
          };
        }

        return { ok: false, status: 404, json: async () => ({ detail: "Not Found" }) };
      })
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <ThemeProvider>
        <QueryClientProvider client={qc}>
          <MemoryRouter initialEntries={["/"]}>
            <AppRoutes />
          </MemoryRouter>
        </QueryClientProvider>
      </ThemeProvider>
    );

    expect(
      await screen.findByText("Workspace Authentication Required")
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Access Key"), { target: { value: "wrong" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid access key.");

    fireEvent.change(screen.getByLabelText("Access Key"), {
      target: { value: "valid-secret-123" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    expect(await screen.findByText("Welcome to Multi-Agent Research Platform")).toBeInTheDocument();
    const signOutBtn = screen.getByRole("button", { name: "Sign out" });
    fireEvent.click(signOutBtn);

    await waitFor(() => {
      expect(screen.getByText("Workspace Authentication Required")).toBeInTheDocument();
    });
  });

  it("shows configuration warning when auth is enabled without a valid server key", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        status: 200,
        json: async () => ({
          auth_enabled: true,
          authenticated: false,
          configured: false,
        }),
      }))
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <ThemeProvider>
        <QueryClientProvider client={qc}>
          <MemoryRouter initialEntries={["/"]}>
            <AppRoutes />
          </MemoryRouter>
        </QueryClientProvider>
      </ThemeProvider>
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("APP_ACCESS_KEY");
  });
});
