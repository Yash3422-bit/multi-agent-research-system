import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/services/api";

const newResearchSchema = z.object({
  research_question: z
    .string()
    .trim()
    .min(5, "Research question must be at least 5 characters.")
    .max(500, "Research question cannot exceed 500 characters."),
  research_context: z
    .string()
    .max(1000, "Context cannot exceed 1000 characters.")
    .optional(),
  research_depth: z.enum(["basic", "advanced"]),
  max_sources: z.coerce
    .number()
    .int("Must be a whole number.")
    .min(1, "Minimum 1 source.")
    .max(20, "Maximum 20 sources."),
  search_preferences_text: z.string().max(400, "Search preferences are too long.").optional(),
});

type FormValues = z.infer<typeof newResearchSchema>;

export function NewResearchPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(newResearchSchema),
    defaultValues: {
      research_question: "",
      research_context: "",
      research_depth: "basic",
      max_sources: 8,
      search_preferences_text: "",
    },
  });

  const questionValue = watch("research_question") || "";
  const contextValue = watch("research_context") || "";

  const submitMutation = useMutation({
    mutationFn: api.submitResearch,
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
      queryClient.invalidateQueries({ queryKey: ["research-history"] });
      navigate(`/research/${created.research_id}`);
    },
  });

  const onSubmit = (values: FormValues) => {
    const prefs = (values.search_preferences_text || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 5);

    submitMutation.mutate({
      research_question: values.research_question.trim(),
      research_context: values.research_context?.trim() || null,
      research_depth: values.research_depth,
      max_sources: values.max_sources,
      search_preferences: prefs,
    });
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">New Research Project</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-zinc-400">
          Configure your research scope and launch the Researcher → Analyst → Writer workflow.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Research Parameters</CardTitle>
          <CardDescription>
            Provide a focused question and optional constraints for source discovery.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label htmlFor="research_question" className="text-sm font-medium">
                  Research Question *
                </label>
                <span className="text-xs text-slate-400">{questionValue.length}/500</span>
              </div>
              <Textarea
                id="research_question"
                placeholder="e.g., What are the latest developments and security risks in multi-agent AI systems?"
                rows={3}
                {...register("research_question")}
              />
              {errors.research_question && (
                <p className="text-xs text-rose-600 dark:text-rose-400" role="alert">
                  {errors.research_question.message}
                </p>
              )}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label htmlFor="research_context" className="text-sm font-medium">
                  Optional Research Context
                </label>
                <span className="text-xs text-slate-400">{contextValue.length}/1000</span>
              </div>
              <Textarea
                id="research_context"
                placeholder="Optional focus area, industry domain, or constraints..."
                rows={2}
                {...register("research_context")}
              />
              {errors.research_context && (
                <p className="text-xs text-rose-600 dark:text-rose-400" role="alert">
                  {errors.research_context.message}
                </p>
              )}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="research_depth" className="text-sm font-medium">
                  Search Depth
                </label>
                <Select id="research_depth" {...register("research_depth")}>
                  <option value="basic">Basic (Fast)</option>
                  <option value="advanced">Advanced (Deeper snippets)</option>
                </Select>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="max_sources" className="text-sm font-medium">
                  Maximum Sources (1–20)
                </label>
                <Input
                  id="max_sources"
                  type="number"
                  min={1}
                  max={20}
                  {...register("max_sources")}
                />
                {errors.max_sources && (
                  <p className="text-xs text-rose-600 dark:text-rose-400" role="alert">
                    {errors.max_sources.message}
                  </p>
                )}
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="search_preferences_text" className="text-sm font-medium">
                Optional Search Preferences (comma-separated, up to 5)
              </label>
              <Input
                id="search_preferences_text"
                placeholder="e.g., benchmarks, coordination overhead, security mitigations"
                {...register("search_preferences_text")}
              />
            </div>

            {submitMutation.isError && (
              <div
                role="alert"
                className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300"
              >
                {(submitMutation.error as Error).message}
              </div>
            )}

            <div className="flex justify-end">
              <Button type="submit" disabled={submitMutation.isPending}>
                <Sparkles className="h-4 w-4" />
                {submitMutation.isPending ? "Launching Workflow..." : "Start Research"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
