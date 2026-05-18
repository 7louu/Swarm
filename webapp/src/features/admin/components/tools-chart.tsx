"use client";

import { useMemo } from "react";
import { Label, Pie, PieChart } from "recharts";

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

  const totalCalls = useMemo(
    () => top.reduce((sum, t) => sum + t.total, 0),
    [top],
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
        name: t.tool_name,
        value: t.total,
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

  if (!top.length) {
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
          Call volume by tool
        </p>
      </div>
      <div className="flex flex-col gap-4 p-4">
        <ChartContainer
          config={chartConfig}
          className="mx-auto h-[220px] w-full max-w-[280px]"
        >
          <PieChart>
            <ChartTooltip
              cursor={false}
              content={<ChartTooltipContent nameKey="name" hideLabel />}
            />
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              innerRadius={65}
              outerRadius={100}
              strokeWidth={2}
              stroke="var(--card)"
            >
              <Label
                content={({ viewBox }) => {
                  if (viewBox && "cx" in viewBox && "cy" in viewBox) {
                    const cx = viewBox.cx ?? 0;
                    const cy = viewBox.cy ?? 0;
                    return (
                      <text x={cx} y={cy} textAnchor="middle">
                        <tspan
                          x={cx}
                          y={cy - 8}
                          style={{
                            fill: "var(--foreground)",
                            fontSize: 22,
                            fontWeight: 700,
                          }}
                        >
                          {totalCalls.toLocaleString()}
                        </tspan>
                        <tspan
                          x={cx}
                          y={cy + 12}
                          style={{
                            fill: "var(--muted-foreground)",
                            fontSize: 11,
                          }}
                        >
                          total calls
                        </tspan>
                      </text>
                    );
                  }
                }}
              />
            </Pie>
          </PieChart>
        </ChartContainer>

        <ol className="space-y-2 px-1">
          {top.map((item, idx) => (
            <li key={item.tool_name} className="flex items-center gap-3 text-xs">
              <span
                aria-hidden
                className="h-2.5 w-2.5 shrink-0 rounded-sm"
                style={{ background: PALETTE[idx % PALETTE.length] }}
              />
              <span className="min-w-0 flex-1 truncate font-medium">
                {item.tool_name}
              </span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

