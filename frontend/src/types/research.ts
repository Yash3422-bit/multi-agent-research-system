export type ResearchStatus = "pending" | "running" | "completed" | "failed" | "cancelled";
export type ResearchDepth = "basic" | "advanced";

export interface DependencyStatus {
  status: "ok" | "unavailable" | "unconfigured";
  detail: string;
}

export interface ReadyResponse {
  status: "ready" | "degraded";
  checks: Record<string, DependencyStatus>;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
}

export interface SourceItem {
  reference_number: number;
  title: string;
  url: string;
  content: string;
  source_type: string;
  source_quality: string;
}

export interface ResearchCreateRequest {
  research_question: string;
  research_context?: string | null;
  research_depth: ResearchDepth;
  max_sources: number;
  search_preferences: string[];
}

export interface ResearchResponse {
  research_id: string;
  status: ResearchStatus;
  research_question: string;
  research_context: string | null;
  research_depth: ResearchDepth;
  max_sources: number;
  research_plan: string[];
  sources: SourceItem[];
  research_findings: string[];
  analysis: string;
  key_insights: string[];
  evidence_gaps: string[];
  final_report: string;
  errors: string[];
  source_count: number;
  has_report: boolean;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
}

export interface ResearchListResponse {
  items: ResearchResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ResearchStatusResponse {
  research_id: string;
  job_id: string;
  status: ResearchStatus;
  current_agent: string | null;
  progress_percent: number;
  cancel_requested: boolean;
  error_detail: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
}

export interface ResearchSourcesResponse {
  research_id: string;
  sources: SourceItem[];
  total: number;
}

export interface ResearchAnalysisResponse {
  research_id: string;
  analysis: string;
  key_insights: string[];
  evidence_gaps: string[];
  supporting_references: SourceItem[];
}

export interface ResearchReportResponse {
  research_id: string;
  research_question: string;
  final_report: string;
  sources: SourceItem[];
  created_at: string | null;
}

export interface CancelResponse {
  research_id: string;
  status: string;
  cancel_requested: boolean;
  message: string;
}

export interface ResearchEventPayload {
  sequence_num: number;
  event_type: string;
  agent_name: string | null;
  status: string;
  message: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface DashboardStatsResponse {
  total_projects: number;
  completed_projects: number;
  running_projects: number;
  failed_projects: number;
  total_sources_collected: number;
  reports_generated: number;
  recent_activity: ResearchResponse[];
}

export interface AuthStatusResponse {
  auth_enabled: boolean;
  authenticated: boolean;
  configured: boolean;
}
