import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, BookOpen, FileText, FolderKanban, PlusCircle, Sparkles } from "lucide-react";
import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { StatusBadge } from "@/components/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime, formatDuration } from "@/lib/utils";
import { api } from "@/services/api";

export function DashboardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [question, setQuestion] = React.useState("");
  const [quickError, setQuickError] = React.useState<string | null>(null);

  const { data: stats, isLoading, isError, error } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: api.getDashboardStats,
    refetchInterval: 10000,
  });

  const submitMutation = useMutation({
    mutationFn: api.submitResearch,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
      queryClient.invalidateQueries({ queryKey: ["research-history"] });
      navigate(`/research/${created.research_id}`);
    },
    onError: (err: Error) => {
      setQuickError(err.message);
    },
  });

  const handleQuickSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = question.trim();
    if (cleaned.length < 5) {
      setQuickError("Please enter at least 5 characters for your research question.");
      return;
    }
    setQuickError(null);
    submitMutation.mutate({
      research_question: cleaned,
      research_depth: "basic",
      max_sources: 8,
      search_preferences: [],
    });
  };

  const chartData = React.useMemo(() => {
    if (!stats?.recent_activity.length) return [];
    return [...stats.recent_activity]
      .reverse()
      .map((item, idx) => ({
        name: `#${idx + 1}`,
        question: item.research_question,
        sources: item.source_count,
        duration: item.duration_seconds ?? 0,
      }));
  }, [stats]);

  return (
    <div className="space-y-6">
      {/* Hero / Quick Research Launch */}
      <Card className="border-slate-200/90 bg-white dark:border-zinc-800 dark:bg-zinc-950">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="text-xl">Welcome to Multi-Agent Research Platform</CardTitle>
              <CardDescription className="mt-1">
                Research Smarter. Analyze Deeper. Generate Better Insights.
              </CardDescription>
            </div>
            <div className="flex gap-2">
              <Link to="/new">
                <Button type="button" variant="outline" size="sm">
                  <PlusCircle className="h-4 w-4" />
                  Advanced Setup
                </Button>
              </Link>
              <Link to="/history">
                <Button type="button" variant="ghost" size="sm">
                  View History
                </Button>
              </Link>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleQuickSubmit} className="flex flex-col gap-3 sm:flex-row">
            <Input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a research question (e.g., How are multi-agent AI systems used in software engineering?)"
              maxLength={500}
              aria-label="Research question"
              className="flex-1"
            />
            <Button type="submit" disabled={submitMutation.isPending}>
              <Sparkles className="h-4 w-4" />
              {submitMutation.isPending ? "Starting..." : "Start Research"}
            </Button>
          </form>
          {quickError && (
            <p className="mt-2 text-xs text-rose-600 dark:text-rose-400" role="alert">
              {quickError}
            </p>
          )}
        </CardContent>
      </Card>

      {/* Real Backend Statistics */}
      {isError ? (
        <Card className="border-rose-200 dark:border-rose-900/60">
          <CardContent className="pt-5 text-sm text-rose-600 dark:text-rose-400">
            Unable to load dashboard statistics: {(error as Error).message}
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Total Research Projects</CardDescription>
              <FolderKanban className="h-4 w-4 text-slate-400" />
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                <div className="text-2xl font-bold">{stats?.total_projects ?? 0}</div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Total Sources Collected</CardDescription>
              <BookOpen className="h-4 w-4 text-slate-400" />
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                <div className="text-2xl font-bold">{stats?.total_sources_collected ?? 0}</div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Reports Generated</CardDescription>
              <FileText className="h-4 w-4 text-slate-400" />
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                <div className="text-2xl font-bold">{stats?.reports_generated ?? 0}</div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardDescription>Active / Completed</CardDescription>
              <Sparkles className="h-4 w-4 text-slate-400" />
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <Skeleton className="h-8 w-24" />
              ) : (
                <div className="text-2xl font-bold">
                  {stats?.running_projects ?? 0}{" "}
                  <span className="text-sm font-normal text-slate-500 dark:text-zinc-400">
                    / {stats?.completed_projects ?? 0} done
                  </span>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Activity Chart & Recent History */}
      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>Recent Research History</CardTitle>
            <CardDescription>Latest persisted research projects and their status</CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="space-y-3">
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
              </div>
            ) : !stats?.recent_activity.length ? (
              <div className="rounded-lg border border-dashed border-slate-200 p-6 text-center text-sm text-slate-500 dark:border-zinc-800 dark:text-zinc-400">
                No research runs yet. Submit a question above to launch your first multi-agent workflow.
              </div>
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-zinc-800">
                {stats.recent_activity.map((item) => (
                  <div
                    key={item.research_id}
                    className="flex flex-col justify-between gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0 flex-1">
                      <Link
                        to={`/research/${item.research_id}`}
                        className="line-clamp-1 text-sm font-medium text-slate-900 hover:text-blue-600 dark:text-zinc-100 dark:hover:text-blue-400"
                      >
                        {item.research_question}
                      </Link>
                      <p className="mt-0.5 text-xs text-slate-500 dark:text-zinc-400">
                        {formatDateTime(item.created_at)} · {item.source_count} sources ·{" "}
                        {formatDuration(item.duration_seconds)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={item.status} />
                      <Link to={`/research/${item.research_id}`}>
                        <Button type="button" variant="ghost" size="sm" aria-label="Open project">
                          <ArrowRight className="h-4 w-4" />
                        </Button>
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Recent Activity Metrics</CardTitle>
            <CardDescription>Sources collected across recent runs</CardDescription>
          </CardHeader>
          <CardContent>
            {!chartData.length ? (
              <div className="flex h-48 items-center justify-center rounded-lg border border-dashed border-slate-200 text-xs text-slate-500 dark:border-zinc-800 dark:text-zinc-400">
                Metrics appear after your first research run.
              </div>
            ) : (
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="name" fontSize={12} />
                    <YAxis allowDecimals={false} fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="sources" name="Sources" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
