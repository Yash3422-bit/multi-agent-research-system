import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ExternalLink } from "lucide-react";
import * as React from "react";
import { useParams } from "react-router-dom";
import { ResearchTabs } from "@/components/ResearchTabs";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/services/api";

const SOURCE_TYPES = [
  { value: "", label: "All Source Types" },
  { value: "academic_or_research", label: "Academic or Research" },
  { value: "official_documentation", label: "Official Documentation" },
  { value: "technical_blog", label: "Technical Blog" },
  { value: "possible_research", label: "Possible Research" },
  { value: "other_or_unverified", label: "Unverified / Other" },
];

const QUALITY_VARIANT: Record<string, "success" | "warning" | "default"> = {
  potentially_reliable: "success",
  needs_review: "warning",
  unverified: "default",
};

function isSafeHttpUrl(raw: string): boolean {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function SourcesPage() {
  const { id = "" } = useParams();
  const [sourceType, setSourceType] = React.useState("");

  const { data: project } = useQuery({
    queryKey: ["research-detail", id],
    queryFn: () => api.getResearch(id),
    enabled: Boolean(id),
  });

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["research-sources", id, sourceType],
    queryFn: () => api.getSources(id, sourceType || undefined),
    enabled: Boolean(id),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight sm:text-2xl">
          Collected Research Sources
        </h1>
        {project && (
          <p className="mt-1 text-sm text-slate-500 dark:text-zinc-400">
            {project.research_question}
          </p>
        )}
      </div>

      <ResearchTabs
        researchId={id}
        sourceCount={project?.source_count}
        hasReport={project?.has_report}
      />

      {/* Heuristic credibility disclaimer */}
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 p-3.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
        <p>
          <strong>Important:</strong> Source type classifications and quality labels (
          <code>potentially_reliable</code>, <code>needs_review</code>, <code>unverified</code>) are
          heuristic domain assessments—not proof of credibility or peer review. Always verify
          claims using the original links.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600 dark:text-zinc-400">
          Showing <strong>{data?.total ?? 0}</strong> source(s)
        </p>
        <div className="w-full sm:w-64">
          <Select
            value={sourceType}
            onChange={(e) => setSourceType(e.target.value)}
            aria-label="Filter by source type"
          >
            {SOURCE_TYPES.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
        </div>
      </div>

      {isError ? (
        <Card className="border-rose-200 dark:border-rose-900/60">
          <CardContent className="pt-5 text-sm text-rose-600 dark:text-rose-400">
            Failed to load sources: {(error as Error).message}
          </CardContent>
        </Card>
      ) : isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Skeleton className="h-40 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      ) : !data?.sources.length ? (
        <Card>
          <CardHeader>
            <CardTitle>No sources available</CardTitle>
            <CardDescription>
              No matching sources were collected for this filter or research status.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.sources.map((src) => (
            <Card key={src.reference_number} className="flex flex-col justify-between">
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700 dark:bg-zinc-800 dark:text-zinc-200">
                    [{src.reference_number}]
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant="default">{src.source_type}</Badge>
                    <Badge variant={QUALITY_VARIANT[src.source_quality] ?? "default"}>
                      {src.source_quality}
                    </Badge>
                  </div>
                </div>
                <CardTitle className="pt-1 text-base">{src.title}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="line-clamp-4 text-xs leading-relaxed text-slate-600 dark:text-zinc-300">
                  {src.content || "No excerpt available."}
                </p>
                {isSafeHttpUrl(src.url) && (
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 break-all text-xs font-medium text-blue-600 hover:underline dark:text-blue-400"
                  >
                    <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                    <span>{src.url}</span>
                  </a>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
