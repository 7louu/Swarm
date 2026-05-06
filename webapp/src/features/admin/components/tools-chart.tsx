"use client";

import { useMemo } from "react";
import {
  PolarAngleAxis,
  RadialBar,
  RadialBarChart,
} from "recharts";

import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import type { ToolsAnalyticsResponse } from "@/features/admin/types";

const PALETTE = [
  "var(--agent-router)",
  "var(--agent-tech)",
  "var(--agent-sales)",
  "var(--agent-pm)",
  "var(--agent-marketing)",
];

const MAX_TOOLS = 5;

interface ToolsChartProps {
  data: ToolsAnalyticsResponse | undefined;
  loading?: boolean;
}

export function ToolsChart({ data, loading }: ToolsChartProps) {
  const top = useMemo(
    () => (data?.tools ?? []).slice(0, MAX_TOOLS),
    [data],
  );

  const chartConfig = useMemo<ChartConfig>(() => {
    const cfg: ChartConfig = {};
    top.forEach((t, i) => {
      cfg[t.tool_name] = {
        label: t.tool_name,
        color: PALETTE[i % PALETTE.length],
      };
    });
    return cfg;
  }, [top]);

  const chartData = useMemo(
    () =>
      top.map((t, i) => ({
        tool: t.tool_name,
        value: Math.round(t.success_rate * 100),
        total: t.total,
        avg_latency_ms: t.avg_latency_ms,
        fill: PALETTE[i % PALETTE.length],
      })),
    [top],
  );

  if (loading) {
    return (
      <div className="rounded-xl border border-border/60 bg-card">
        <div className="border-b border-border/60 px-5 py-4">
          <div className="h-4 w-20 animate-pulse rounded bg-muted/60" />
        </div>
        <div className="flex items-center justify-center p-6">
          <div className="h-[200px] w-[200px] animate-pulse rounded-full bg-muted/30" />
        </div>
      </div>
    );
  }

  if (!chartData.length) {
    return (
      <div className="flex h-full min-h-[300px] items-center justify-center rounded-xl border border-dashed border-border/60 bg-card text-sm text-muted-foreground">
        No tool calls in the selected window.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-border/60 bg-card">
      <div className="border-b border-border/60 px-5 py-4">
        <h3 className="text-sm font-semibold">Top tools</h3>
        <p className="mt-0.5 text-xs text-muted-foreground">
          Success rate by tool
        </p>
      </div>
      <div className="flex flex-col gap-4 p-4">
        <ChartContainer
          config={chartConfig}
          className="mx-auto h-[220px] w-full max-w-[280px]"
        >
          <RadialBarChart
            data={chartData}
            innerRadius="20%"
            outerRadius="90%"
            startAngle={90}
            endAngle={-270}
          >
            <PolarAngleAxis
              type="number"
              domain={[0, 100]}
              tick={false}
              axisLine={false}
            />
            <RadialBar
              dataKey="value"
              background={{ fill: "hsl(var(--muted) / 0.5)" }}
              cornerRadius={4}
            />
            <ChartTooltip
              cursor={false}
              content={
                <ChartTooltipContent
                  nameKey="tool"
                  formatter={(value, _name, item) => {
                    const p = item.payload as
                      | { tool?: string; total?: number }
                      | undefined;
                    return (
                      <div className="flex flex-col gap-0.5">
                        <span className="font-medium">{p?.tool}</span>
                        <span className="text-muted-foreground">
                          {value}% success &middot;{" "}
                          {p?.total?.toLocaleString()} calls
                        </span>
                      </div>
                    );
                  }}
                />
              }
            />
          </RadialBarChart>
        </ChartContainer>

        <ol className="space-y-2 px-1">
          {chartData.map((item, idx) => (
            <li key={item.tool} className="flex items-center gap-3 text-xs">
              <span
                aria-hidden
                className="h-2.5 w-2.5 shrink-0 rounded-sm"
                style={{ background: PALETTE[idx % PALETTE.length] }}
              />
              <span className="min-w-0 flex-1 truncate font-medium">
                {item.tool}
              </span>
              <span className="tabular-nums text-muted-foreground">
                {item.value}%
              </span>
              <span className="tabular-nums text-muted-foreground/60">
                {item.total.toLocaleString()}
              </span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

