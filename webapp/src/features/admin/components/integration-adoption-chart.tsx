"use client";

import type { IntegrationAdoption } from "@/features/admin/types";

interface IntegrationAdoptionChartProps {
  data: IntegrationAdoption | undefined;
  loading?: boolean;
}

interface Row {
  label: string;
  pct: number;
}

function colorFor(pct: number): string {
  if (pct >= 0.5) return "var(--agent-sales)";
  if (pct >= 0.2) return "var(--agent-pm)";
  return "var(--destructive)";
}

function formatPct(pct: number): string {
  return `${Math.round(pct * 100)}%`;
}

export function IntegrationAdoptionChart({
  data,
  loading,
}: IntegrationAdoptionChartProps) {
  if (loading) {
    return (
      <div className="h-64 animate-pulse rounded-lg border border-border/60 bg-muted/30" />
    );
  }

  const rows: Row[] = [
    { label: "HubSpot", pct: data?.hubspot_pct ?? 0 },
    { label: "Jira", pct: data?.jira_pct ?? 0 },
    { label: "LinkedIn", pct: data?.linkedin_pct ?? 0 },
  ];

  return (
    <div className="rounded-lg border border-border/60 bg-card p-4">
      <h3 className="mb-3 text-sm font-semibold">Integration adoption</h3>
      <ul className="space-y-4">
        {rows.map((row) => {
          const widthPct = Math.max(0, Math.min(1, row.pct)) * 100;
          return (
            <li key={row.label}>
              <div className="flex items-baseline justify-between text-xs">
                <span className="font-medium">{row.label}</span>
                <span className="tabular-nums text-muted-foreground">
                  {formatPct(row.pct)}
                </span>
              </div>
              <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full transition-[width]"
                  style={{
                    width: `${widthPct}%`,
                    background: colorFor(row.pct),
                  }}
                />
              </div>
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-[11px] text-muted-foreground">
        Percentage of users with an active connection per integration.
      </p>
    </div>
  );
}
