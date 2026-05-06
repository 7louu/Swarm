"use client";

import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";

import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import type { MessagesSeriesResponse } from "@/features/admin/types";

const KNOWN_AGENTS = [
  "router",
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
] as const;

const chartConfig = {
  router:          { label: "Router",          color: "var(--agent-router)" },
  tech_support:    { label: "Tech Support",    color: "var(--agent-tech)" },
  sales:           { label: "Sales",           color: "var(--agent-sales)" },
  project_manager: { label: "Project Manager", color: "var(--agent-pm)" },
  marketing:       { label: "Marketing",       color: "var(--agent-marketing)" },
} satisfies ChartConfig;

interface MessagesChartProps {
  data: MessagesSeriesResponse | undefined;
  loading?: boolean;
}

function formatDay(iso: string): string {
  const d = new Date(iso + "T00:00:00Z");
  return d.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

export function MessagesChart({ data, loading }: MessagesChartProps) {
  const chartData = useMemo(() => {
    if (!data) return [];
    const byDay = new Map<string, Record<string, number>>();
    for (const point of data.points) {
      const bucket = byDay.get(point.day) ?? {};
      bucket[point.agent] = (bucket[point.agent] ?? 0) + point.count;
      byDay.set(point.day, bucket);
    }
    return Array.from(byDay.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([day, agents]) => ({
        day: formatDay(day),
        router:          agents.router          ?? 0,
        tech_support:    agents.tech_support    ?? 0,
        sales:           agents.sales           ?? 0,
        project_manager: agents.project_manager ?? 0,
        marketing:       agents.marketing       ?? 0,
      }));
  }, [data]);

  const visibleAgents = useMemo(
    () => KNOWN_AGENTS.filter((a) => data?.agents.includes(a) ?? true),
    [data],
  );

  const tickInterval =
    chartData.length <= 14 ? 0 : chartData.length <= 35 ? 6 : 13;

  if (loading) {
    return (
      <div className="h-[360px] animate-pulse rounded-xl border border-border/60 bg-muted/30" />
    );
  }

  if (!chartData.length) {
    return (
      <div className="flex h-[360px] items-center justify-center rounded-xl border border-dashed border-border/60 bg-card text-sm text-muted-foreground">
        No messages in the selected window.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-border/60 bg-card">
      <div className="flex items-baseline justify-between gap-3 border-b border-border/60 px-5 py-4">
        <h3 className="text-sm font-semibold">Messages per day</h3>
        {data?.total_turns !== undefined ? (
          <span className="text-xs tabular-nums text-muted-foreground">
            {data.total_turns.toLocaleString()} turns total
          </span>
        ) : null}
      </div>
      <div className="px-2 pb-4 pt-4">
        <ChartContainer config={chartConfig} className="h-[272px] w-full">
          <BarChart data={chartData} barCategoryGap="30%" maxBarSize={32}>
            <CartesianGrid
              vertical={false}
              strokeDasharray="3 3"
              className="stroke-border/40"
            />
            <XAxis
              dataKey="day"
              tickLine={false}
              axisLine={false}
              tickMargin={8}
              interval={tickInterval}
              tick={{ fontSize: 11 }}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              tickMargin={4}
              width={28}
              tick={{ fontSize: 11 }}
            />
            <ChartTooltip
              cursor={{ fill: "hsl(var(--muted) / 0.4)" }}
              content={<ChartTooltipContent indicator="dot" />}
            />
            <ChartLegend content={<ChartLegendContent />} />
            {visibleAgents.map((agent, idx) => (
              <Bar
                key={agent}
                dataKey={agent}
                stackId="stack"
                fill={`var(--color-${agent})`}
                radius={
                  idx === visibleAgents.length - 1
                    ? [4, 4, 0, 0]
                    : idx === 0
                      ? [0, 0, 4, 4]
                      : 0
                }
              />
            ))}
          </BarChart>
        </ChartContainer>
      </div>
    </div>
  );
}

