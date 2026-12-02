import { Badge } from "@/components/ui/badge";
import type { ResearchStatus } from "@/types/research";

const STATUS_MAP: Record<
  ResearchStatus,
  { label: string; variant: "default" | "info" | "success" | "warning" | "danger" }
> = {
  pending: { label: "Pending", variant: "default" },
  running: { label: "Running", variant: "info" },
  completed: { label: "Completed", variant: "success" },
  failed: { label: "Failed", variant: "danger" },
  cancelled: { label: "Cancelled", variant: "warning" },
};

export function StatusBadge({ status }: { status: ResearchStatus }) {
  const cfg = STATUS_MAP[status] ?? { label: status, variant: "default" as const };
  return (
    <Badge variant={cfg.variant}>
      <span
        className={
          status === "running"
            ? "h-1.5 w-1.5 animate-pulse rounded-full bg-current"
            : "h-1.5 w-1.5 rounded-full bg-current"
        }
      />
      {cfg.label}
    </Badge>
  );
}
