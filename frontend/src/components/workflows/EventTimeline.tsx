"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Cpu,
  Radio,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { streamWorkflowEvents, type WorkflowEvent } from "@/lib/api";

const CITATION_REGEX = /\[([a-zA-Z0-9_:-]+:[a-zA-Z0-9_:-]+)\]/g;

function extractCitations(payload: Record<string, unknown>): string[] {
  const found = new Set<string>();
  const raw = JSON.stringify(payload);
  let match: RegExpExecArray | null = CITATION_REGEX.exec(raw);
  while (match !== null) {
    found.add(`[${match[1]}]`);
    match = CITATION_REGEX.exec(raw);
  }
  CITATION_REGEX.lastIndex = 0;
  return Array.from(found);
}

type EventFilter = "all" | "node_transition" | "tool_call" | "hitl_paused";

export function EventTimeline({ workflowId }: { workflowId: string }) {
  const [events, setEvents] = useState<WorkflowEvent[]>([]);
  const [streamState, setStreamState] = useState<"live" | "closed" | "error">(
    "live"
  );
  const [streamError, setStreamError] = useState<string | null>(null);
  const [filter, setFilter] = useState<EventFilter>("all");

  useEffect(() => {
    const controller = new AbortController();
    const seenIds = new Set<string>();
    setEvents([]);
    setStreamState("live");
    setStreamError(null);

    void streamWorkflowEvents({
      workflowId,
      signal: controller.signal,
      onEvent: (event) => {
        if (seenIds.has(event.event_id)) {
          return;
        }
        seenIds.add(event.event_id);
        setEvents((prev) => [...prev, event]);
      },
      onError: (err) => {
        setStreamState("error");
        setStreamError(err.message);
      },
      onClose: () => {
        setStreamState("closed");
      },
    });

    return () => {
      controller.abort();
    };
  }, [workflowId]);

  const timingEntries = useMemo(
    () =>
      events.filter(
        (e) =>
          e.event_type === "node_transition" &&
          e.node &&
          typeof e.duration_ms === "number"
      ),
    [events]
  );

  const maxDurationMs = useMemo(
    () =>
      Math.max(1, ...timingEntries.map((e) => Math.max(1, e.duration_ms ?? 1))),
    [timingEntries]
  );

  const totalDurationMs = useMemo(
    () => timingEntries.reduce((acc, e) => acc + (e.duration_ms ?? 0), 0),
    [timingEntries]
  );

  const visibleEvents = useMemo(() => {
    if (filter === "all") {
      return events;
    }
    return events.filter((e) => e.event_type === filter);
  }, [events, filter]);

  return (
    <section className="occ-panel p-6">
      {/* Header & Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-nexora-border pb-4">
        <div className="flex items-center gap-2.5">
          <Activity className="h-4 w-4 text-nexora-accent" />
          <div>
            <h3 className="text-sm font-semibold text-nexora-text">
              Live SSE Execution Trace & Tool Call Timeline
            </h3>
            <p className="font-mono text-[11px] text-nexora-muted">
              {events.length} events captured · Cumulative node latency:{" "}
              {totalDurationMs}ms
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`occ-badge ${
              streamState === "live"
                ? "border-nexora-emerald/35 bg-nexora-emerald/15 text-nexora-emerald"
                : streamState === "error"
                  ? "border-nexora-rose/40 bg-nexora-rose/15 text-nexora-rose"
                  : "border-slate-500/35 bg-slate-500/15 text-slate-300"
            }`}
          >
            <Radio
              className={`h-3 w-3 ${streamState === "live" ? "animate-pulse" : ""}`}
            />
            <span>
              {streamState === "live"
                ? "Streaming Live"
                : streamState === "error"
                  ? "Stream Error"
                  : "Stream Complete"}
            </span>
          </span>

          {(
            [
              ["all", "All"],
              ["node_transition", "Transitions"],
              ["tool_call", "Tool Calls"],
              ["hitl_paused", "HITL"],
            ] as const
          ).map(([val, label]) => (
            <button
              key={val}
              type="button"
              onClick={() => setFilter(val)}
              className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                filter === val
                  ? "border-nexora-accent bg-nexora-accent/15 text-nexora-accent"
                  : "border-nexora-border bg-nexora-elevated text-nexora-muted hover:text-nexora-text"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {streamError ? (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-3 text-xs text-nexora-rose">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{streamError}</span>
        </div>
      ) : null}

      {/* Proportional Node Latency Timing Bars */}
      {timingEntries.length > 0 ? (
        <div className="mt-5 rounded-lg border border-nexora-border bg-nexora-elevated/40 p-4">
          <p className="font-mono text-[11px] font-semibold uppercase tracking-wider text-nexora-muted">
            Node Execution Timing Bars
          </p>
          <div className="mt-3 space-y-2">
            {timingEntries.map((ev) => {
              const ms = ev.duration_ms ?? 0;
              const widthPct = Math.max(4, Math.round((ms / maxDurationMs) * 100));
              return (
                <div
                  key={`bar-${ev.event_id}`}
                  className="grid grid-cols-[160px_1fr_64px] items-center gap-3 font-mono text-xs"
                >
                  <span className="truncate text-nexora-text">{ev.node}</span>
                  <div className="h-2 overflow-hidden rounded-full bg-nexora-bg">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-nexora-accent to-nexora-indigo"
                      style={{ width: `${widthPct}%` }}
                    />
                  </div>
                  <span className="text-right text-nexora-muted">{ms}ms</span>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Chronological Event Feed */}
      <div className="mt-5 space-y-3">
        {visibleEvents.length === 0 ? (
          <p className="py-8 text-center text-xs text-nexora-muted">
            Waiting for telemetry events from LangGraph engine...
          </p>
        ) : (
          visibleEvents.map((ev) => {
            const citations = extractCitations(ev.payload ?? {});
            const isTool = ev.event_type === "tool_call";
            const isHitl = ev.event_type === "hitl_paused";
            const isComplete = ev.event_type === "workflow_complete";
            const isError = ev.event_type === "node_error";

            const cardBorder = isHitl
              ? "border-nexora-amber/40 bg-nexora-amber/10"
              : isTool
                ? "border-nexora-indigo/40 bg-nexora-indigo/10"
                : isComplete
                  ? "border-nexora-emerald/40 bg-nexora-emerald/10"
                  : isError
                    ? "border-nexora-rose/40 bg-nexora-rose/10"
                    : "border-nexora-border bg-nexora-elevated/40";

            return (
              <article
                key={ev.event_id}
                className={`rounded-lg border p-3.5 ${cardBorder}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-mono text-xs">
                    {isTool ? (
                      <Wrench className="h-3.5 w-3.5 text-indigo-300" />
                    ) : isHitl ? (
                      <ShieldAlert className="h-3.5 w-3.5 text-nexora-amber" />
                    ) : isComplete ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-nexora-emerald" />
                    ) : isError ? (
                      <AlertTriangle className="h-3.5 w-3.5 text-nexora-rose" />
                    ) : (
                      <Cpu className="h-3.5 w-3.5 text-nexora-accent" />
                    )}
                    <span className="font-semibold text-nexora-text">
                      {ev.event_type}
                    </span>
                    {ev.node ? (
                      <span className="rounded bg-nexora-bg/80 px-1.5 py-0.5 text-[11px] text-nexora-accent">
                        {ev.node}
                      </span>
                    ) : null}
                    {ev.tool ? (
                      <span className="rounded bg-nexora-indigo/25 px-1.5 py-0.5 text-[11px] text-indigo-200">
                        tool:{ev.tool}
                      </span>
                    ) : null}
                    {ev.agent ? (
                      <span className="text-[11px] text-nexora-muted">
                        ({ev.agent})
                      </span>
                    ) : null}
                  </div>

                  <div className="flex items-center gap-3 font-mono text-[11px] text-nexora-muted">
                    {typeof ev.duration_ms === "number" ? (
                      <span>{ev.duration_ms}ms</span>
                    ) : null}
                    <span>{new Date(ev.timestamp).toLocaleTimeString()}</span>
                  </div>
                </div>

                {citations.length > 0 ? (
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    {citations.map((cit) => (
                      <Link
                        key={cit}
                        href={`/knowledge?citation=${encodeURIComponent(cit)}`}
                        className="inline-flex items-center gap-1 rounded border border-nexora-emerald/40 bg-nexora-emerald/15 px-2 py-0.5 font-mono text-[11px] text-nexora-emerald hover:underline"
                      >
                        <BookOpen className="h-3 w-3" />
                        <span>{cit}</span>
                      </Link>
                    ))}
                  </div>
                ) : null}

                {ev.payload && Object.keys(ev.payload).length > 0 ? (
                  <pre className="mt-2 max-h-28 overflow-auto rounded bg-nexora-bg/70 p-2 font-mono text-[11px] text-nexora-muted">
                    {JSON.stringify(ev.payload, null, 2)}
                  </pre>
                ) : null}
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}
