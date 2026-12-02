import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  Radio,
  StopCircle,
  XCircle,
} from "lucide-react";
import * as React from "react";
import { Link, useParams } from "react-router-dom";
import { ResearchTabs } from "@/components/ResearchTabs";
import { StatusBadge } from "@/components/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useResearchStream } from "@/hooks/useResearchStream";
import { formatDateTime, formatDuration } from "@/lib/utils";
import { api } from "@/services/api";
import type { ResearchEventPayload } from "@/types/research";

type AgentStepStatus = "pending" | "running" | "completed" | "failed" | "cancelled";

const AGENTS = [
  {
    key: "researcher",
    label: "Researcher Agent",
    description: "Generates queries, searches Tavily, deduplicates and classifies sources.",
  },
  {
    key: "analyst",
    label: "Analyst Agent",
    description: "Evaluates source excerpts, extracts key insights, and identifies evidence gaps.",
  },
  {
    key: "writer",
    label: "Writer Agent",
    description: "Compiles cited Markdown report and validates reference numbering.",
  },
] as const;

function resolveAgentStatus(
  agentKey: string,
  events: ResearchEventPayload[],
  overallStatus: string | undefined,
  currentAgent: string | null | undefined
): { status: AgentStepStatus; detail: string; elapsed?: string } {
  const agentEvents = events.filter((ev) => ev.agent_name === agentKey);
  const completed = agentEvents.find((ev) => ev.event_type === "agent_completed");
  const started = agentEvents.find((ev) => ev.event_type === "agent_started");

  let elapsed: string | undefined;
  if (started && completed) {
    const ms = new Date(completed.created_at).getTime() - new Date(started.created_at).getTime();
    if (!Number.isNaN(ms) && ms >= 0) {
      elapsed = formatDuration(ms / 1000);
    }
  }

  if (completed) {
    return { status: "completed", detail: completed.message, elapsed };
  }
  if (started || currentAgent === agentKey) {
    if (overallStatus === "failed") {
      return { status: "failed", detail: "Execution failed during this stage." };
    }
    if (overallStatus === "cancelled") {
      return { status: "cancelled", detail: "Cancelled." };
    }
    return {
      status: "running",
      detail: started?.message || "Currently executing...",
    };
  }
  if (overallStatus === "completed") {
    return { status: "completed", detail: "Completed." };
  }
  if (overallStatus === "cancelled") {
    return { status: "cancelled", detail: "Not started (cancelled)." };
  }
  return { status: "pending", detail: "Waiting for previous step." };
}

function StepIcon({ status }: { status: AgentStepStatus }) {
  if (status === "completed") return <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />;
  if (status === "running") return <Loader2 className="h-5 w-5 animate-spin text-blue-600 dark:text-blue-400" />;
  if (status === "failed") return <XCircle className="h-5 w-5 text-rose-600 dark:text-rose-400" />;
  if (status === "cancelled") return <StopCircle className="h-5 w-5 text-amber-600 dark:text-amber-400" />;
  return <Clock className="h-5 w-5 text-slate-400 dark:text-zinc-500" />;
}

export function LiveWorkflowPage() {
  const { id = "" } = useParams();
  const queryClient = useQueryClient();

  const {
    data: project,
    isLoading,
    isError,
    error,
    refetch: refetchProject,
  } = useQuery({
    queryKey: ["research-detail", id],
    queryFn: () => api.getResearch(id),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      return st === "pending" || st === "running" ? 3000 : false;
    },
  });

  const { data: jobStatus, refetch: refetchStatus } = useQuery({
    queryKey: ["research-status", id],
    queryFn: () => api.getStatus(id),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      return st === "pending" || st === "running" ? 2000 : false;
    },
  });

  const handleTerminal = React.useCallback(() => {
    void refetchProject();
    void refetchStatus();
    queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
    queryClient.invalidateQueries({ queryKey: ["research-history"] });
  }, [queryClient, refetchProject, refetchStatus]);

  const { events, connected, streamError } = useResearchStream({
    researchId: id,
    enabled: Boolean(id),
    initialStatus: project?.status,
    onTerminal: handleTerminal,
  });

  const cancelMutation = useMutation({
    mutationFn: () => api.cancelResearch(id),
    onSuccess: () => {
      void refetchStatus();
      void refetchProject();
    },
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-44 w-full" />
      </div>
    );
  }

  if (isError || !project) {
    return (
      <Card className="border-rose-200 dark:border-rose-900/60">
        <CardContent className="pt-5 text-sm text-rose-600 dark:text-rose-400">
          Could not load research project: {(error as Error)?.message || "Not found"}
        </CardContent>
      </Card>
    );
  }

  const activeStatus = jobStatus?.status ?? project.status;
  const isRunning = activeStatus === "pending" || activeStatus === "running";
  const progress = jobStatus?.progress_percent ?? (activeStatus === "completed" ? 100 : 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={activeStatus} />
            {connected && (
              <Badge variant="info">
                <Radio className="h-3 w-3 animate-pulse" />
                Live SSE connected
              </Badge>
            )}
            <span className="text-xs text-slate-500 dark:text-zinc-400">
              Started {formatDateTime(project.created_at)}
            </span>
          </div>
          <h1 className="text-xl font-bold tracking-tight sm:text-2xl">
            {project.research_question}
          </h1>
        </div>

        <div className="flex flex-wrap gap-2">
          {isRunning && (
            <Button
              type="button"
              variant="destructive"
              size="sm"
              disabled={cancelMutation.isPending || jobStatus?.cancel_requested}
              onClick={() => cancelMutation.mutate()}
            >
              <StopCircle className="h-4 w-4" />
              {jobStatus?.cancel_requested ? "Cancelling..." : "Cancel Job"}
            </Button>
          )}
          {project.has_report && (
            <Link to={`/research/${id}/report`}>
              <Button type="button" size="sm">
                <FileText className="h-4 w-4" />
                Open Report
              </Button>
            </Link>
          )}
        </div>
      </div>

      <ResearchTabs
        researchId={id}
        sourceCount={project.source_count}
        hasReport={project.has_report}
      />

      {streamError && isRunning && (
        <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{streamError}</span>
        </div>
      )}

      {(activeStatus === "failed" && (jobStatus?.error_detail || project.errors[0])) && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{jobStatus?.error_detail || project.errors[0]}</span>
        </div>
      )}

      {/* Overall Backend Progress */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle>Three-Agent Workflow Progress</CardTitle>
            <span className="text-sm font-semibold">{progress}%</span>
          </div>
          <CardDescription>
            Status updates are driven strictly by persisted LangGraph backend events.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-zinc-800">
            <div
              className="h-full rounded-full bg-blue-600 transition-all duration-300"
              style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
            />
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            {AGENTS.map((agent) => {
              const step = resolveAgentStatus(
                agent.key,
                events,
                activeStatus,
                jobStatus?.current_agent
              );
              return (
                <div
                  key={agent.key}
                  className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-4 dark:border-zinc-800 dark:bg-zinc-900/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <StepIcon status={step.status} />
                      <h3 className="text-sm font-semibold">{agent.label}</h3>
                    </div>
                    {step.elapsed && (
                      <span className="text-xs text-slate-500 dark:text-zinc-400">
                        {step.elapsed}
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-xs text-slate-500 dark:text-zinc-400">
                    {agent.description}
                  </p>
                  <p className="mt-2 text-xs font-medium text-slate-800 dark:text-zinc-200">
                    {step.detail}
                  </p>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Planned Queries & Event Timeline */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Planned Search Queries</CardTitle>
            <CardDescription>Queries dispatched to Researcher Agent</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-sm">
              {project.research_plan.map((q, idx) => (
                <li
                  key={idx}
                  className="rounded-lg border border-slate-200/70 bg-slate-50 px-3 py-2 text-slate-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
                >
                  {idx + 1}. {q}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Live Execution Log</CardTitle>
            <CardDescription>Real-time events streamed from backend SSE</CardDescription>
          </CardHeader>
          <CardContent>
            {!events.length ? (
              <p className="text-sm text-slate-500 dark:text-zinc-400">
                Waiting for workflow events...
              </p>
            ) : (
              <ol className="max-h-72 space-y-2 overflow-y-auto pr-1 text-xs">
                {events.map((ev) => (
                  <li
                    key={ev.sequence_num}
                    className="flex items-start justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2 dark:border-zinc-800 dark:bg-zinc-900/50"
                  >
                    <div>
                      <span className="font-semibold text-slate-800 dark:text-zinc-200">
                        [{ev.event_type}]
                      </span>{" "}
                      <span className="text-slate-600 dark:text-zinc-300">{ev.message}</span>
                    </div>
                    <span className="shrink-0 text-[11px] text-slate-400">
                      #{ev.sequence_num}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
