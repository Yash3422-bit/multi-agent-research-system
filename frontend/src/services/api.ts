import type {
  AuthStatusResponse,
  CancelResponse,
  DashboardStatsResponse,
  ReadyResponse,
  ResearchAnalysisResponse,
  ResearchCreateRequest,
  ResearchListResponse,
  ResearchReportResponse,
  ResearchResponse,
  ResearchSourcesResponse,
  ResearchStatusResponse,
} from "@/types/research";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") || "/api/v1";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    if (response.status === 401 && path !== "/auth/login") {
      window.dispatchEvent(new Event("research-auth-expired"));
    }
    let detail = `Request failed (${response.status})`;
    try {
      const parsed = (await response.json()) as { detail?: string; error?: string };
      if (parsed.detail) detail = parsed.detail;
    } catch {
      // Fallback to HTTP status message when response is not JSON.
    }
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  getAuthStatus: async (): Promise<AuthStatusResponse> => {
    const response = await fetch(`${API_BASE}/auth/status`, {
      credentials: "include",
    });
    if (response.status === 404) {
      return { auth_enabled: false, authenticated: true, configured: true };
    }
    if (!response.ok) {
      throw new ApiError(`Auth check failed (${response.status})`, response.status);
    }
    return (await response.json()) as AuthStatusResponse;
  },

  login: (accessKey: string) =>
    requestJson<AuthStatusResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ access_key: accessKey }),
    }),

  logout: () =>
    requestJson<AuthStatusResponse>("/auth/logout", {
      method: "POST",
    }),

  getReadiness: async (): Promise<ReadyResponse> => {
    const response = await fetch(`${API_BASE}/ready`, { credentials: "include" });
    const data = (await response.json()) as ReadyResponse;
    return data;
  },

  getDashboardStats: () => requestJson<DashboardStatsResponse>("/dashboard/stats"),

  submitResearch: (payload: ResearchCreateRequest) =>
    requestJson<ResearchResponse>("/research", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listResearch: (params?: {
    search?: string;
    status?: string;
    sort?: "newest" | "oldest";
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.status) qs.set("status", params.status);
    if (params?.sort) qs.set("sort", params.sort);
    if (params?.limit !== undefined) qs.set("limit", String(params.limit));
    if (params?.offset !== undefined) qs.set("offset", String(params.offset));
    const query = qs.toString();
    return requestJson<ResearchListResponse>(`/research${query ? `?${query}` : ""}`);
  },

  getResearch: (id: string) => requestJson<ResearchResponse>(`/research/${encodeURIComponent(id)}`),

  getStatus: (id: string) =>
    requestJson<ResearchStatusResponse>(`/research/${encodeURIComponent(id)}/status`),

  getSources: (id: string, sourceType?: string) => {
    const qs = sourceType ? `?source_type=${encodeURIComponent(sourceType)}` : "";
    return requestJson<ResearchSourcesResponse>(`/research/${encodeURIComponent(id)}/sources${qs}`);
  },

  getAnalysis: (id: string) =>
    requestJson<ResearchAnalysisResponse>(`/research/${encodeURIComponent(id)}/analysis`),

  getReport: (id: string) =>
    requestJson<ResearchReportResponse>(`/research/${encodeURIComponent(id)}/report`),

  cancelResearch: (id: string) =>
    requestJson<CancelResponse>(`/research/${encodeURIComponent(id)}/cancel`, {
      method: "POST",
    }),

  deleteResearch: (id: string) =>
    requestJson<void>(`/research/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),

  getEventsUrl: (id: string, afterSeq = 0) =>
    `${API_BASE}/research/${encodeURIComponent(id)}/events?after_seq=${afterSeq}`,

  getDownloadUrl: (id: string) =>
    `${API_BASE}/research/${encodeURIComponent(id)}/report/download`,
};
