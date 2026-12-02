import { useQuery } from "@tanstack/react-query";
import { Check, Copy, Download, Printer } from "lucide-react";
import * as React from "react";
import Markdown from "react-markdown";
import { useParams } from "react-router-dom";
import rehypeHighlight from "rehype-highlight";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import { ResearchTabs } from "@/components/ResearchTabs";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/services/api";

interface HeadingItem {
  id: string;
  text: string;
  level: number;
}

function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function extractHeadings(markdown: string): HeadingItem[] {
  const items: HeadingItem[] = [];
  for (const line of markdown.split("\n")) {
    const match = /^(#{2,3})\s+(.+)$/.exec(line.trim());
    if (match) {
      const text = match[2].replace(/#+\s*$/, "").trim();
      items.push({ id: slugify(text), text, level: match[1].length });
    }
  }
  return items;
}

/**
 * Insert paragraph breaks between bracketed reference entries (`[1] ...`)
 * inside the References section so Markdown renders one reference per line.
 */
function formatReportForDisplay(markdown: string): string {
  const lines = markdown.split("\n");
  let inReferences = false;
  const formatted: string[] = [];

  for (const line of lines) {
    const trimmed = line.trim();
    if (/^##\s+/.test(trimmed)) {
      inReferences = /^##\s+(?:\d+\.\s*)?References\b/i.test(trimmed);
    }

    if (inReferences && /^\[\d+\]\s+/.test(trimmed) && formatted.at(-1)?.trim() !== "") {
      formatted.push("");
    }
    formatted.push(line);
  }

  return formatted.join("\n");
}

export function ReportPage() {
  const { id = "" } = useParams();
  const [copied, setCopied] = React.useState(false);

  const { data: project } = useQuery({
    queryKey: ["research-detail", id],
    queryFn: () => api.getResearch(id),
    enabled: Boolean(id),
  });

  const { data: report, isLoading, isError, error } = useQuery({
    queryKey: ["research-report", id],
    queryFn: () => api.getReport(id),
    enabled: Boolean(id),
  });

  const headings = React.useMemo(
    () => (report?.final_report ? extractHeadings(report.final_report) : []),
    [report?.final_report]
  );

  const displayReport = React.useMemo(
    () => (report?.final_report ? formatReportForDisplay(report.final_report) : ""),
    [report?.final_report]
  );

  const handleCopy = async () => {
    if (!report?.final_report) return;
    try {
      await navigator.clipboard.writeText(report.final_report);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard API unavailable in restricted contexts.
    }
  };

  return (
    <div className="space-y-6">
      <div className="no-print flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight sm:text-2xl">Research Report</h1>
          {project && (
            <p className="mt-1 text-sm text-slate-500 dark:text-zinc-400">
              {project.research_question}
            </p>
          )}
        </div>

        {report?.final_report && (
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" onClick={handleCopy}>
              {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
              {copied ? "Copied" : "Copy Markdown"}
            </Button>
            <a href={api.getDownloadUrl(id)} download>
              <Button type="button" variant="outline" size="sm">
                <Download className="h-4 w-4" />
                Download .md
              </Button>
            </a>
            <Button type="button" size="sm" onClick={() => window.print()}>
              <Printer className="h-4 w-4" />
              Print / Save PDF
            </Button>
          </div>
        )}
      </div>

      <ResearchTabs
        researchId={id}
        sourceCount={project?.source_count}
        hasReport={project?.has_report}
      />

      {isError ? (
        <Card className="border-rose-200 dark:border-rose-900/60">
          <CardContent className="pt-5 text-sm text-rose-600 dark:text-rose-400">
            Failed to load report: {(error as Error).message}
          </CardContent>
        </Card>
      ) : isLoading ? (
        <Skeleton className="h-96 w-full" />
      ) : !report?.final_report ? (
        <Card>
          <CardHeader>
            <CardTitle>Report Not Ready Yet</CardTitle>
            <CardDescription>
              The Writer Agent generates the Markdown report after Researcher and Analyst finish.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-4">
          {/* Outline navigation */}
          {headings.length > 0 && (
            <aside className="no-print lg:col-span-1">
              <Card className="sticky top-20">
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Report Sections</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-1.5 text-xs">
                    {headings.map((h) => (
                      <li key={h.id} className={h.level === 3 ? "pl-3" : ""}>
                        <a
                          href={`#${h.id}`}
                          className="block truncate text-slate-600 hover:text-blue-600 dark:text-zinc-400 dark:hover:text-blue-400"
                        >
                          {h.text}
                        </a>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </aside>
          )}

          {/* Rendered Markdown */}
          <Card className={headings.length > 0 ? "lg:col-span-3" : "lg:col-span-4"}>
            <CardContent className="pt-6">
              <article className="space-y-4 text-sm leading-7 text-slate-800 dark:text-zinc-200">
                <Markdown
                  remarkPlugins={[remarkGfm]}
                  rehypePlugins={[rehypeSanitize, rehypeHighlight]}
                  components={{
                    h1: ({ children }) => (
                      <h1 className="border-b border-slate-200 pb-2 text-2xl font-bold tracking-tight dark:border-zinc-800">
                        {children}
                      </h1>
                    ),
                    h2: ({ children }) => {
                      const text = String(children);
                      return (
                        <h2
                          id={slugify(text)}
                          className="mt-6 scroll-mt-20 text-lg font-semibold tracking-tight text-slate-900 dark:text-zinc-100"
                        >
                          {children}
                        </h2>
                      );
                    },
                    h3: ({ children }) => {
                      const text = String(children);
                      return (
                        <h3
                          id={slugify(text)}
                          className="mt-4 scroll-mt-20 text-base font-semibold text-slate-900 dark:text-zinc-100"
                        >
                          {children}
                        </h3>
                      );
                    },
                    ul: ({ children }) => (
                      <ul className="list-disc space-y-1 pl-6">{children}</ul>
                    ),
                    ol: ({ children }) => (
                      <ol className="list-decimal space-y-1 pl-6">{children}</ol>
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
                    table: ({ children }) => (
                      <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-zinc-800">
                        <table className="w-full border-collapse text-left text-xs">
                          {children}
                        </table>
                      </div>
                    ),
                    th: ({ children }) => (
                      <th className="border-b border-slate-200 bg-slate-50 px-3 py-2 font-semibold dark:border-zinc-800 dark:bg-zinc-900">
                        {children}
                      </th>
                    ),
                    td: ({ children }) => (
                      <td className="border-b border-slate-100 px-3 py-2 dark:border-zinc-800">
                        {children}
                      </td>
                    ),
                    pre: ({ children }) => (
                      <pre className="overflow-x-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100 dark:bg-zinc-900">
                        {children}
                      </pre>
                    ),
                    code: ({ children, className }) =>
                      className ? (
                        <code className={className}>{children}</code>
                      ) : (
                        <code className="rounded bg-slate-100 px-1 py-0.5 text-xs dark:bg-zinc-800">
                          {children}
                        </code>
                      ),
                  }}
                >
                  {displayReport}
                </Markdown>
              </article>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
