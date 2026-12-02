import * as React from "react";
import { Button } from "@/components/ui/button";

interface State {
  hasError: boolean;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-[300px] flex-col items-center justify-center gap-3 p-6 text-center">
          <h2 className="text-lg font-semibold">Something went wrong rendering this view.</h2>
          <p className="text-sm text-slate-500 dark:text-zinc-400">
            Reload the page or return to the dashboard.
          </p>
          <Button type="button" onClick={() => window.location.assign("/")}>
            Return to Dashboard
          </Button>
        </div>
      );
    }
    return this.props.children;
  }
}
