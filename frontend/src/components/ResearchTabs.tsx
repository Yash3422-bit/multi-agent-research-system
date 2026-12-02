import { Activity, BookOpen, FileText, Lightbulb } from "lucide-react";
import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";

interface ResearchTabsProps {
  researchId: string;
  sourceCount?: number;
  hasReport?: boolean;
}

export function ResearchTabs({ researchId, sourceCount, hasReport }: ResearchTabsProps) {
  const tabs = [
    {
      to: `/research/${researchId}`,
      label: "Live Workflow",
      icon: Activity,
      end: true,
    },
    {
      to: `/research/${researchId}/sources`,
      label: sourceCount !== undefined ? `Sources (${sourceCount})` : "Sources",
      icon: BookOpen,
      end: false,
    },
    {
      to: `/research/${researchId}/analysis`,
      label: "Analysis & Insights",
      icon: Lightbulb,
      end: false,
    },
    {
      to: `/research/${researchId}/report`,
      label: hasReport ? "Report Ready" : "Report",
      icon: FileText,
      end: false,
    },
  ];

  return (
    <div className="no-print flex flex-wrap gap-1.5 border-b border-slate-200 pb-3 dark:border-zinc-800">
      {tabs.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            cn(
              "inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
              isActive
                ? "bg-blue-600 text-white"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-100"
            )
          }
        >
          <Icon className="h-4 w-4" />
          <span>{label}</span>
        </NavLink>
      ))}
    </div>
  );
}
