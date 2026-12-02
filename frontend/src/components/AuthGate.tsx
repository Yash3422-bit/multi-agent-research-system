import { Lock } from "lucide-react";
import * as React from "react";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useOptionalAuth } from "@/contexts/AuthContext";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const auth = useOptionalAuth();
  const [accessKey, setAccessKey] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  if (!auth) return <>{children}</>;

  if (auth.isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500 dark:bg-zinc-950 dark:text-zinc-400">
        Verifying workspace access...
      </div>
    );
  }

  if (!auth.status?.auth_enabled || auth.status.authenticated) {
    return <>{children}</>;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessKey.trim()) {
      setError("Please enter the workspace access key.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await auth.login(accessKey);
      setAccessKey("");
    } catch (err) {
      setError((err as Error).message || "Invalid access key.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 p-4 dark:bg-zinc-950">
      <div className="absolute top-4 right-4">
        <ThemeToggle />
      </div>

      <Card className="w-full max-w-md border-slate-200 dark:border-zinc-800">
        <CardHeader>
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-lg bg-blue-600 text-white">
            <Lock className="h-5 w-5" />
          </div>
          <CardTitle>Workspace Authentication Required</CardTitle>
          <CardDescription>
            Enter the configured access key to unlock the Multi-Agent Research Platform.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!auth.status.configured ? (
            <div
              role="alert"
              className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-300"
            >
              Server authentication is enabled, but <code>APP_ACCESS_KEY</code> is missing or
              shorter than 8 characters. Update your environment configuration and restart the
              backend.
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="workspace-access-key" className="text-sm font-medium">
                  Access Key
                </label>
                <Input
                  id="workspace-access-key"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Enter workspace access key"
                  value={accessKey}
                  onChange={(e) => setAccessKey(e.target.value)}
                />
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300"
                >
                  {error}
                </div>
              )}

              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? "Signing in..." : "Sign In"}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
