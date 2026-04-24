"use client";

import { useMemo } from "react";

import type { MessagesSeriesResponse } from "@/features/admin/types";

interface MessagesChartProps {
  data: MessagesSeriesResponse | undefined;
  loading?: boolean;
}

const AGENT_COLOR: Record<string, string> = {
  router: "var(--agent-router)",
  tech_support: "var(--agent-tech)",
  sales: "var(--agent-sales)",
  project_manager: "var(--agent-pm)",
  marketing: "var(--agent-marketing)",
};

function colorFor(agent: string): string {
  return AGENT_COLOR[agent] ?? "var(--muted-foreground)";
}

interface DayBucket {
  day: string;
  total: number;
  segments: { agent: string; count: number }[];
}

export function MessagesChart({ data, loading }: MessagesChartProps) {
  const buckets = useMemo<DayBucket[]>(() => {
    if (!data) return [];
    const map = new Map<string, DayBucket>();
    for (const point of data.points) {
      const existing = map.get(point.day);
      if (existing) {
        existing.total += point.count;
        existing.segments.push({ agent: point.agent, count: point.count });
      } else {
        map.set(point.day, {
          day: point.day,
          total: point.count,
          segments: [{ agent: point.agent, count: point.count }],
        });
      }
    }
    return Array.from(map.values()).sort((a, b) =>
      a.day.localeCompare(b.day),
    );
  }, [data]);

  if (loading) {
    return (
      <div className="h-64 animate-pulse rounded-lg border border-border/60 bg-muted/30" />
    );
  }
  if (!buckets.length) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-border/60 bg-card text-sm text-muted-foreground">
        No messages in the selected window.
      </div>
    );
  }

  const max = Math.max(...buckets.map((b) => b.total), 1);
  const barWidth = 100 / buckets.length;
  const innerBarWidth = Math.max(barWidth * 0.7, 1);
  const offset = (barWidth - innerBarWidth) / 2;

  return (
    <div className="rounded-lg border border-border/60 bg-card p-4">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold">Messages per day</h3>
        <ul className="flex flex-wrap gap-3 text-xs text-muted-foreground">
          {data?.agents.map((agent) => (
            <li key={agent} className="flex items-center gap-1.5">
              <span
                aria-hidden
                className="inline-block h-2.5 w-2.5 rounded-sm"
                style={{ background: colorFor(agent) }}
              />
              {agent}
            </li>
          ))}
        </ul>
      </div>
      <svg
        role="img"
        aria-label="Messages per day stacked by agent"
        viewBox="0 0 100 60"
        preserveAspectRatio="none"
        className="h-56 w-full"
      >
        {buckets.map((bucket, idx) => {
          const x = idx * barWidth + offset;
          let yCursor = 60;
          return (
            <g key={bucket.day}>
              {bucket.segments.map((segment) => {
                const h = (segment.count / max) * 56;
                yCursor -= h;
                return (
                  <rect
                    key={segment.agent}
                    x={x}
                    y={yCursor}
                    width={innerBarWidth}
                    height={h}
                    fill={colorFor(segment.agent)}
                  >
                    <title>{`${bucket.day} - ${segment.agent}: ${segment.count}`}</title>
                  </rect>
                );
              })}
            </g>
          );
        })}
      </svg>
      <div className="mt-2 grid text-[10px] text-muted-foreground"
        style={{ gridTemplateColumns: `repeat(${buckets.length}, minmax(0, 1fr))` }}
      >
        {buckets.map((bucket) => (
          <span key={bucket.day} className="truncate text-center">
            {bucket.day.slice(5)}
          </span>
        ))}
      </div>
    </div>
  );
}
