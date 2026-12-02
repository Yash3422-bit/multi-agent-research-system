import { useQuery } from "@tanstack/react-query";
import { AlertCircle, ExternalLink, Lightbulb } from "lucide-react";
import Markdown from "react-markdown";
import { useParams } from "react-router-dom";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import { ResearchTabs } from "@/components/ResearchTabs";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/services/api";

function AnalysisMarkdown({ content, className }: { content: string; className?: string }) {
  return (
    <div className={className}>
      <Markdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeSanitize]}
        components={{
          h2: ({ children }) => (
            <h2 className="mt-4 mb-1.5 text-base font-semibold text-slate-900 first:mt-0 dark:text-zinc-100">
              {children}
            </h2>
          ),
          h3: ({ children }) => (
            <h3 className="mt-3 mb-1 text-sm font-semibold text-slate-900 first:mt-0 dark:text-zinc-100">
              {children}
            </h3>
          ),
          p: ({ children }) => <p className="mb-2.5 last:mb-0">{children}</p>,
          ul: ({ children }) => (
            <ul className="mb-2.5 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="mb-2.5 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>
          ),
          strong: ({ children }) => (
            <strong className="font-semibold text-slate-900 dark:text-zinc-100">{children}</strong>
          ),
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-blue-600 underline-offset-2 hover:underline dark:text-blue-400"
            >
              {children}
            </a>
          ),
          code: ({ children }) => (
            <code className="rounded bg-slate-200/70 px-1 py-0.5 text-xs dark:bg-zinc-800">
              {children}
            </code>
          ),
        }}
      >
        {content}
      </Markdown>
    </div>
  );
}

export function AnalysisPage() {
  const { id = "" } = useParams();

  const { data: project } = useQuery({
    queryKey: ["research-detail", id],
    queryFn: () => api.getResearch(id),
    enabled: Boolean(id),
  });

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["research-analysis", id],
    queryFn: () => api.getAnalysis(id),
    enabled: Boolean(id),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight sm:text-2xl">Analysis & Insights</h1>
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

      {/* Section anchor links */}
      <nav aria-label="Analysis sections" className="flex flex-wrap gap-2 text-xs">
        <a
          href="#detailed-analysis"
          className="rounded-md border border-slate-200 px-2.5 py-1 hover:bg-slate-100 dark:border-zinc-800 dark:hover:bg-zinc-900"
        >
          Detailed Analysis
        </a>
        <a
          href="#key-insights"
          className="rounded-md border border-slate-200 px-2.5 py-1 hover:bg-slate-100 dark:border-zinc-800 dark:hover:bg-zinc-900"
        >
          Key Insights
        </a>
        <a
          href="#evidence-gaps"
          className="rounded-md border border-slate-200 px-2.5 py-1 hover:bg-slate-100 dark:border-zinc-800 dark:hover:bg-zinc-900"
        >
          Evidence Gaps & Limitations
        </a>
        <a
          href="#supporting-references"
          className="rounded-md border border-slate-200 px-2.5 py-1 hover:bg-slate-100 dark:border-zinc-800 dark:hover:bg-zinc-900"
        >
          Supporting References
        </a>
      </nav>

      {isError ? (
        <Card className="border-rose-200 dark:border-rose-900/60">
          <CardContent className="pt-5 text-sm text-rose-600 dark:text-rose-400">
            Failed to load analysis: {(error as Error).message}
          </CardContent>
        </Card>
      ) : isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-36 w-full" />
          <Skeleton className="h-36 w-full" />
        </div>
      ) : !data ? null : (
        <div className="space-y-6">
          <Card id="detailed-analysis">
            <CardHeader>
              <CardTitle>Detailed Analysis</CardTitle>
              <CardDescription>
                Evidence-grounded synthesis preserving original source citations
              </CardDescription>
            </CardHeader>
            <CardContent>
              {data.analysis ? (
                <AnalysisMarkdown
                  content={data.analysis}
                  className="text-sm leading-relaxed text-slate-700 dark:text-zinc-200"
                />
              ) : (
                <p className="text-sm leading-relaxed text-slate-500 dark:text-zinc-400">
                  Analysis has not completed yet.
                </p>
              )}
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card id="key-insights">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Lightbulb className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                  <CardTitle>Key Insights</CardTitle>
                </div>
              </CardHeader>
              <CardContent>
                {!data.key_insights.length ? (
                  <p className="text-sm text-slate-500 dark:text-zinc-400">
                    No key insights extracted yet.
                  </p>
                ) : (
                  <ul className="space-y-2.5 text-sm">
                    {data.key_insights.map((insight, idx) => (
                      <li
                        key={idx}
                        className="rounded-lg border border-slate-200/70 bg-slate-50 p-3 dark:border-zinc-800 dark:bg-zinc-900/50"
                      >
                        <AnalysisMarkdown content={insight.replace(/^[-*•]\s+/, "")} />
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card id="evidence-gaps">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                  <CardTitle>Evidence Gaps & Limitations</CardTitle>
                </div>
              </CardHeader>
              <CardContent>
                {!data.evidence_gaps.length ? (
                  <p className="text-sm text-slate-500 dark:text-zinc-400">
                    No evidence gaps recorded yet.
                  </p>
                ) : (
                  <ul className="space-y-2.5 text-sm">
                    {data.evidence_gaps.map((gap, idx) => (
                      <li
                        key={idx}
                        className="rounded-lg border border-amber-200/60 bg-amber-50/50 p-3 dark:border-amber-900/40 dark:bg-amber-950/20"
                      >
                        <AnalysisMarkdown content={gap.replace(/^[-*•]\s+/, "")} />
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>

          <Card id="supporting-references">
            <CardHeader>
              <CardTitle>Supporting References</CardTitle>
              <CardDescription>Original numbered references cited by Analyst Agent</CardDescription>
            </CardHeader>
            <CardContent>
              {!data.supporting_references.length ? (
                <p className="text-sm text-slate-500 dark:text-zinc-400">
                  No supporting references stored.
                </p>
              ) : (
                <ol className="space-y-2 text-sm">
                  {data.supporting_references.map((ref) => (
                    <li key={ref.reference_number} className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">[{ref.reference_number}]</span>
                      <span>{ref.title}</span>
                      <a
                        href={ref.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline dark:text-blue-400"
                      >
                        <ExternalLink className="h-3 w-3" />
                        <span>Open source</span>
                      </a>
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
