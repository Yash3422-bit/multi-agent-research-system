import * as React from "react";
import { api } from "@/services/api";
import type { ResearchEventPayload, ResearchStatus } from "@/types/research";

const TERMINAL_STATUSES = new Set<ResearchStatus>(["completed", "failed", "cancelled"]);

interface UseResearchStreamOptions {
  researchId: string;
  enabled: boolean;
  initialStatus?: ResearchStatus;
  onTerminal?: () => void;
}

export function useResearchStream({
  researchId,
  enabled,
  initialStatus,
  onTerminal,
}: UseResearchStreamOptions) {
  const [events, setEvents] = React.useState<ResearchEventPayload[]>([]);
  const [connected, setConnected] = React.useState(false);
  const [streamError, setStreamError] = React.useState<string | null>(null);
  const lastSeqRef = React.useRef(0);
  const terminalReachedRef = React.useRef(false);
  const onTerminalRef = React.useRef(onTerminal);
  onTerminalRef.current = onTerminal;

  React.useEffect(() => {
    setEvents([]);
    lastSeqRef.current = 0;
    terminalReachedRef.current = false;
    setStreamError(null);
  }, [researchId]);

  React.useEffect(() => {
    if (!enabled || !researchId) return;
    if (terminalReachedRef.current) return;
    if (initialStatus && TERMINAL_STATUSES.has(initialStatus) && lastSeqRef.current > 0) {
      return;
    }

    let closed = false;
    let source: EventSource | null = null;
    let reconnectTimer: number | null = null;

    const connect = () => {
      if (closed) return;
      const url = api.getEventsUrl(researchId, lastSeqRef.current);
      source = new EventSource(url, { withCredentials: true });

      source.onopen = () => {
        if (closed) return;
        setConnected(true);
        setStreamError(null);
      };

      const handleEvent = (rawEvent: MessageEvent<string>) => {
        if (closed) return;
        try {
          const parsed = JSON.parse(rawEvent.data) as ResearchEventPayload;
          if (parsed.sequence_num <= lastSeqRef.current) return;
          lastSeqRef.current = parsed.sequence_num;

          setEvents((prev) => {
            if (prev.some((e) => e.sequence_num === parsed.sequence_num)) return prev;
            return [...prev, parsed];
          });

          if (
            parsed.event_type === "workflow_completed" ||
            parsed.event_type === "workflow_failed" ||
            parsed.event_type === "workflow_cancelled"
          ) {
            terminalReachedRef.current = true;
            source?.close();
            setConnected(false);
            onTerminalRef.current?.();
          }
        } catch {
          // Ignore malformed event payloads safely.
        }
      };

      const eventTypes = [
        "job_queued",
        "workflow_started",
        "agent_started",
        "agent_completed",
        "workflow_completed",
        "workflow_failed",
        "workflow_cancelled",
        "cancellation_requested",
      ];
      source.addEventListener("connected", () => {
        if (!closed) {
          setConnected(true);
          setStreamError(null);
        }
      });
      for (const typeName of eventTypes) {
        source.addEventListener(typeName, handleEvent as EventListener);
      }

      source.onerror = () => {
        if (closed) return;
        setConnected(false);
        source?.close();
        if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
        setStreamError("Connection interrupted — reconnecting to live workflow...");
        reconnectTimer = window.setTimeout(connect, 1500);
      };
    };

    connect();

    return () => {
      closed = true;
      setConnected(false);
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      source?.close();
    };
  }, [researchId, enabled, initialStatus]);

  return { events, connected, streamError };
}
