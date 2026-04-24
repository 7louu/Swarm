"use client";

import type { ToolsAnalyticsResponse } from "@/features/admin/types";

interface ToolsChartProps {
  data: ToolsAnalyticsResponse | undefined;
  loading?: boolean;
}

export function ToolsChart({ data, loading }: ToolsChartProps) {
  if (loading) {
    return (
      <div className="h-64 animate-pulse rounded-lg border border-border/60 bg-muted/30" />
    );
  }
  if (!data || data.tools.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-border/60 bg-card text-sm text-muted-foreground">
        No tool calls in the selected window.
      </div>
    );
  }

  const max = Math.max(...data.tools.map((t) => t.total), 1);

  return (
    <div className="rounded-lg border border-border/60 bg-card p-4">
      <h3 className="mb-3 text-sm font-semibold">Top tools</h3>
      <ul className="space-y-2.5">
        {data.tools.map((tool) => {
          const widthPct = (tool.total / max) * 100;
          const rate = Math.round(tool.success_rate * 100);
          const rateClass =
            rate >= 95
              ? "text-emerald-600 dark:text-emerald-400"
              : rate >= 80
                ? "text-amber-600 dark:text-amber-400"
                : "text-rose-600 dark:text-rose-400";
          return (
            <li key={tool.tool_name}>
              <div className="flex items-baseline justify-between gap-2 text-xs">
                <span className="truncate font-medium">{tool.tool_name}</span>
                <span className="tabular-nums text-muted-foreground">
                  {tool.total} calls
                  <span className={`ml-2 ${rateClass}`}>{rate}%</span>
                  <span className="ml-2 text-muted-foreground/70">
                    {tool.avg_latency_ms}ms
                  </span>
                </span>
              </div>
              <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary"
                  style={{ width: `${widthPct}%` }}
                />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
