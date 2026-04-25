"use client";

import type { ArtifactsAnalyticsResponse } from "@/features/admin/types";

interface ArtifactsChartProps {
  data: ArtifactsAnalyticsResponse | undefined;
  loading?: boolean;
}

const STATUS_COLOR: Record<string, string> = {
  open: "var(--agent-router)",
  in_progress: "var(--agent-pm)",
  resolved: "var(--agent-sales)",
  closed: "var(--muted-foreground)",
  new: "var(--agent-router)",
  contacted: "var(--agent-tech)",
  qualified: "var(--agent-pm)",
  converted: "var(--agent-sales)",
  lost: "var(--agent-marketing)",
  draft: "var(--muted-foreground)",
  pending_approval: "var(--agent-pm)",
  approved: "var(--agent-sales)",
  rejected: "var(--agent-marketing)",
  posted: "var(--agent-router)",
  failed: "var(--destructive)",
  active: "var(--agent-sales)",
  on_hold: "var(--agent-pm)",
  completed: "var(--agent-router)",
  archived: "var(--muted-foreground)",
};

function colorFor(status: string): string {
  return STATUS_COLOR[status] ?? "var(--muted-foreground)";
}

export function ArtifactsChart({ data, loading }: ArtifactsChartProps) {
  if (loading) {
    return (
      <div className="h-64 animate-pulse rounded-lg border border-border/60 bg-muted/30" />
    );
  }
  const breakdowns = data?.breakdowns ?? [];
  const hasAny = breakdowns.some((b) =>
    b.items.some((it) => it.count > 0),
  );
  if (!hasAny) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-border/60 bg-card text-sm text-muted-foreground">
        No artifacts yet.
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-border/60 bg-card p-4">
      <h3 className="mb-3 text-sm font-semibold">Artifact status</h3>
      <ul className="space-y-4">
        {breakdowns.map((bd) => {
          const total = bd.items.reduce((s, it) => s + it.count, 0);
          if (total === 0) {
            return (
              <li key={bd.entity}>
                <div className="flex items-baseline justify-between text-xs">
                  <span className="font-medium capitalize">{bd.entity}</span>
                  <span className="text-muted-foreground">0</span>
                </div>
                <div className="mt-1 h-2 w-full rounded-full bg-muted" />
              </li>
            );
          }
          return (
            <li key={bd.entity}>
              <div className="flex items-baseline justify-between text-xs">
                <span className="font-medium capitalize">{bd.entity}</span>
                <span className="tabular-nums text-muted-foreground">
                  {total}
                </span>
              </div>
              <div className="mt-1 flex h-2 w-full overflow-hidden rounded-full bg-muted">
                {bd.items.map((it) => {
                  const w = (it.count / total) * 100;
                  if (w === 0) return null;
                  return (
                    <span
                      key={it.status}
                      className="h-full"
                      style={{ width: `${w}%`, background: colorFor(it.status) }}
                      title={`${it.status}: ${it.count}`}
                    />
                  );
                })}
              </div>
              <ul className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-muted-foreground">
                {bd.items.map((it) => (
                  <li key={it.status} className="flex items-center gap-1">
                    <span
                      aria-hidden
                      className="inline-block h-1.5 w-1.5 rounded-sm"
                      style={{ background: colorFor(it.status) }}
                    />
                    {it.status} ({it.count})
                  </li>
                ))}
              </ul>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
