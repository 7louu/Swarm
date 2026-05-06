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
  const displayValue =
    !loading && typeof value === "number" ? value.toLocaleString() : value;

  return (
    <div className="relative overflow-hidden rounded-xl border border-border/60 bg-card p-5">
      {/* Top accent hairline */}
      <span
        aria-hidden
        className="absolute inset-x-0 top-0 h-[2px]"
        style={{ background: accent }}
      />
      <div className="flex items-start justify-between gap-3">
        <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
          {label}
        </p>
        {icon ? (
          <span
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg"
            style={{
              background: `color-mix(in srgb, ${accent} 15%, transparent)`,
              color: accent,
            }}
            aria-hidden
          >
            {icon}
          </span>
        ) : null}
      </div>
      <p
        className={cn(
          "mt-3 font-heading text-3xl font-semibold tabular-nums tracking-tight",
          loading && "animate-pulse text-muted-foreground/40",
        )}
      >
        {loading ? "—" : displayValue}
      </p>
      {hint ? (
        <p className="mt-1 text-xs text-muted-foreground">{hint}</p>
      ) : null}
    </div>
  );
}
