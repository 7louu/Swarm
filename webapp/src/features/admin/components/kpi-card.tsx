import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface KpiCardProps {
  label: string;
  value: number | string;
  hint?: string;
  accent?: string;
  icon?: ReactNode;
  loading?: boolean;
}

export function KpiCard({
  label,
  value,
  hint,
  accent = "var(--primary)",
  icon,
  loading = false,
}: KpiCardProps) {
  return (
    <div className="relative overflow-hidden rounded-lg border border-border/60 bg-card p-4">
      <span
        aria-hidden
        className="absolute inset-y-0 left-0 w-1"
        style={{ background: accent }}
      />
      <div className="flex items-center justify-between gap-3 pl-2">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {label}
        </p>
        {icon ? (
          <span className="text-muted-foreground" aria-hidden>
            {icon}
          </span>
        ) : null}
      </div>
      <div className="pl-2 pt-2">
        <p
          className={cn(
            "font-heading text-2xl font-semibold tabular-nums tracking-tight",
            loading && "animate-pulse text-muted-foreground/60",
          )}
        >
          {loading ? "..." : value}
        </p>
        {hint ? (
          <p className="mt-1 text-xs text-muted-foreground">{hint}</p>
        ) : null}
      </div>
    </div>
  );
}
