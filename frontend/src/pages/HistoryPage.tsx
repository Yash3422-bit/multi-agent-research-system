import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FileText, PlusCircle, Search, Trash2 } from "lucide-react";
import * as React from "react";
import { Link } from "react-router-dom";
import { StatusBadge } from "@/components/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime, formatDuration } from "@/lib/utils";
import { api } from "@/services/api";

export function HistoryPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState("");
  const [sort, setSort] = React.useState<"newest" | "oldest">("newest");
  const [confirmDeleteId, setConfirmDeleteId] = React.useState<string | null>(null);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["research-history", search, statusFilter, sort],
    queryFn: () =>
      api.listResearch({
        search: search.trim() || undefined,
        status: statusFilter || undefined,
        sort,
        limit: 50,
      }),
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteResearch,
    onSuccess: () => {
      setConfirmDeleteId(null);
      queryClient.invalidateQueries({ queryKey: ["research-history"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Research History</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-zinc-400">
            Search, filter, reopen reports, or remove past research projects.
          </p>
        </div>
        <Link to="/new">
          <Button type="button">
            <PlusCircle className="h-4 w-4" />
            New Research
          </Button>
        </Link>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="grid gap-3 pt-5 sm:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search research questions..."
              className="pl-9"
              aria-label="Search history"
            />
          </div>
          <Select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
          >
            <option value="">All statuses</option>
            <option value="completed">Completed</option>
            <option value="running">Running</option>
            <option value="pending">Pending</option>
            <option value="failed">Failed</option>
            <option value="cancelled">Cancelled</option>
          </Select>
          <Select
            value={sort}
            onChange={(e) => setSort(e.target.value as "newest" | "oldest")}
            aria-label="Sort by date"
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </Select>
        </CardContent>
      </Card>

      {/* List */}
      {isError ? (
        <Card className="border-rose-200 dark:border-rose-900/60">
          <CardContent className="pt-5 text-sm text-rose-600 dark:text-rose-400">
            Failed to load history: {(error as Error).message}
          </CardContent>
        </Card>
      ) : isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      ) : !data?.items.length ? (
        <Card>
          <CardHeader>
            <CardTitle>No matching research projects</CardTitle>
            <CardDescription>
              Try clearing your filters or launch a new research question.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-3">
          {data.items.map((item) => (
            <Card key={item.research_id}>
              <CardContent className="flex flex-col justify-between gap-4 pt-5 sm:flex-row sm:items-center">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={item.status} />
                    <span className="text-xs text-slate-500 dark:text-zinc-400">
                      {formatDateTime(item.created_at)}
                    </span>
                    <span className="text-xs text-slate-500 dark:text-zinc-400">
                      · {item.source_count} sources · {formatDuration(item.duration_seconds)}
                    </span>
                  </div>
                  <Link
                    to={`/research/${item.research_id}`}
                    className="block text-base font-medium text-slate-900 hover:text-blue-600 dark:text-zinc-100 dark:hover:text-blue-400"
                  >
                    {item.research_question}
                  </Link>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {item.has_report && (
                    <Link to={`/research/${item.research_id}/report`}>
                      <Button type="button" variant="outline" size="sm">
                        <FileText className="h-4 w-4" />
                        Report
                      </Button>
                    </Link>
                  )}
                  <Link to={`/research/${item.research_id}`}>
                    <Button type="button" variant="secondary" size="sm">
                      Open
                      <ArrowRight className="h-4 w-4" />
                    </Button>
                  </Link>
                  {confirmDeleteId === item.research_id ? (
                    <div className="flex items-center gap-1.5">
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        disabled={deleteMutation.isPending}
                        onClick={() => deleteMutation.mutate(item.research_id)}
                      >
                        Confirm
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => setConfirmDeleteId(null)}
                      >
                        Cancel
                      </Button>
                    </div>
                  ) : (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label={`Delete ${item.research_question}`}
                      onClick={() => setConfirmDeleteId(item.research_id)}
                    >
                      <Trash2 className="h-4 w-4 text-slate-500 hover:text-rose-600" />
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
