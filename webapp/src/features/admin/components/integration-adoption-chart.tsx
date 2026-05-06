"use client";

import { cn } from "@/lib/utils";
import type { IntegrationAdoption } from "@/features/admin/types";

interface IntegrationAdoptionChartProps {
  data: IntegrationAdoption | undefined;
  loading?: boolean;
}

interface Row {
  label: string;
  pct: number;
}

function barColor(pct: number): string {
  if (pct >= 0.5) return "var(--agent-sales)";
  if (pct >= 0.2) return "var(--agent-pm)";
  return "var(--destructive)";
}

function pctClass(pct: number): string {
  if (pct >= 0.5) return "text-emerald-600 dark:text-emerald-400";
  if (pct >= 0.2) return "text-amber-600 dark:text-amber-400";
  return "text-rose-600 dark:text-rose-400";
}

export function IntegrationAdoptionChart({
  data,
  loading,
}: IntegrationAdoptionChartProps) {
  if (loading) {
    return (
      <div className="flex-1 animate-pulse rounded-xl border border-border/60 bg-muted/30" />
    );
  }

  const rows: Row[] = [
    { label: "HubSpot", pct: data?.hubspot_pct ?? 0 },
    { label: "Jira", pct: data?.jira_pct ?? 0 },
    { label: "LinkedIn", pct: data?.linkedin_pct ?? 0 },
  ];

  return (
    <div className="flex-1 rounded-xl border border-border/60 bg-card px-5 py-4">
      <div className="mb-4 flex items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold">Integration adoption</h3>
        <span className="text-[11px] text-muted-foreground">
          % of users connected
        </span>
      </div>
      <ul className="space-y-4">
        {rows.map((row) => {
          const widthPct = Math.max(0, Math.min(1, row.pct)) * 100;
          return (
            <li key={row.label}>
              <div className="mb-1.5 flex items-baseline justify-between gap-2">
                <span className="text-sm font-medium">{row.label}</span>
                <span
                  className={cn(
                    "tabular-nums text-base font-semibold",
                    pctClass(row.pct),
                  )}
                >
                  {Math.round(row.pct * 100)}%
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-muted/60">
                <div
                  className="h-full rounded-full transition-[width] duration-500"
                  style={{ width: `${widthPct}%`, background: barColor(row.pct) }}
                />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

