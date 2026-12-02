import {
  Activity,
  Bot,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  PlusCircle,
  X,
} from "lucide-react";
import * as React from "react";
import { NavLink, Outlet } from "react-router-dom";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useOptionalAuth } from "@/contexts/AuthContext";
import { useReadiness } from "@/hooks/useReadiness";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/new", label: "New Research", icon: PlusCircle, end: false },
  { to: "/history", label: "Research History", icon: History, end: false },
];

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const auth = useOptionalAuth();
  const { data: readiness, isLoading } = useReadiness();

  const readyBadge = React.useMemo(() => {
    if (isLoading) return <Badge variant="default">Checking services...</Badge>;
    if (!readiness) return <Badge variant="danger">Backend offline</Badge>;
    if (readiness.status === "ready") {
      return (
        <Badge variant="success">
          <Activity className="h-3 w-3" />
          All services ready
        </Badge>
      );
    }
    return (
      <Badge variant="warning">
        <Activity className="h-3 w-3" />
        Services degraded
      </Badge>
    );
  }, [isLoading, readiness]);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div className="space-y-6">
        <div className="flex items-center gap-2.5 px-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white shadow-xs">
            <Bot className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold tracking-tight text-slate-900 dark:text-zinc-100">
              Multi-Agent Research
            </p>
            <p className="truncate text-[11px] text-slate-500 dark:text-zinc-400">
              Research Smarter. Analyze Deeper.
            </p>
          </div>
        </div>

        <nav className="space-y-1" aria-label="Primary navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-100"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="rounded-lg border border-slate-200/80 bg-slate-50/80 p-3 text-xs text-slate-600 dark:border-zinc-800 dark:bg-zinc-900/60 dark:text-zinc-400">
        <p className="font-medium text-slate-800 dark:text-zinc-200">Workflow Engine</p>
        <p className="mt-1">Researcher → Analyst → Writer</p>
        <p className="mt-0.5 text-[11px] opacity-80">LangGraph + Ollama + Tavily</p>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-zinc-950 dark:text-zinc-100">
      {/* Desktop Sidebar */}
      <aside className="no-print hidden w-64 shrink-0 border-r border-slate-200 bg-white dark:border-zinc-800 dark:bg-zinc-950 md:block">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 border-r border-slate-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex justify-end p-2">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur-sm dark:border-zinc-800 dark:bg-zinc-950/90 sm:px-6">
          <div className="flex items-center gap-3">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="md:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </Button>
            <span className="text-sm font-medium text-slate-600 dark:text-zinc-400">
              Multi-Agent Research Platform
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            {readyBadge}
            <ThemeToggle />
            {auth?.status?.auth_enabled && auth.status.authenticated && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void auth.logout()}
                aria-label="Sign out"
              >
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">Sign Out</span>
              </Button>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
