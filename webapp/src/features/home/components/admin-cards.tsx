"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string;
  hint?: string;
  tone?: "default" | "success" | "warning" | "danger";
}

const TONE_CLASSES: Record<NonNullable<StatCardProps["tone"]>, string> = {
  default: "text-foreground",
  success: "text-emerald-600 dark:text-emerald-400",
  warning: "text-amber-600 dark:text-amber-400",
  danger: "text-destructive",
};

export function StatCard({ label, value, hint, tone = "default" }: StatCardProps) {
  return (
    <div className="rounded-xl border border-border bg-card p-5">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {label}
      </p>
      <p className={cn("mt-2 text-2xl font-semibold tracking-tight", TONE_CLASSES[tone])}>
        {value}
      </p>
      {hint ? (
        <p className="mt-1 text-xs text-muted-foreground">{hint}</p>
      ) : null}
    </div>
  );
}

// Admin placeholder. Real metrics wire up in L20.
export function TeamOverviewCard() {
  return (
    <section
      aria-labelledby="team-overview-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <h2 id="team-overview-heading" className="text-sm font-semibold tracking-tight">
        Team overview
      </h2>
      <p className="mt-1 text-xs text-muted-foreground">
        Aggregated metrics across all users. Detailed analytics land with
        workspace admin pages.
      </p>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard label="Drafts awaiting approval" value="—" />
        <StatCard label="Active tickets" value="—" />
        <StatCard label="Messages (24h)" value="—" />
      </div>
    </section>
  );
}

interface HealthChecks {
  redis: boolean;
  database: boolean;
  qdrant: boolean;
  llm: boolean;
}

interface HealthData {
  status: "healthy" | "degraded";
  checks: HealthChecks;
}

const SERVICES: Array<{ label: string; key: keyof HealthChecks }> = [
  { label: "Database", key: "database" },
  { label: "Redis", key: "redis" },
  { label: "Qdrant", key: "qdrant" },
  { label: "LLM", key: "llm" },
];

function ServiceRow({
  label,
  ok,
  loading,
}: {
  label: string;
  ok: boolean;
  loading: boolean;
}) {
  return (
    <div className="flex items-center justify-between py-2.5">
      <span className="text-sm">{label}</span>
      {loading ? (
        <span className="text-xs text-muted-foreground">Checking...</span>
      ) : (
        <div className="flex items-center gap-1.5">
          <span
            className={cn(
              "h-2 w-2 rounded-full",
              ok ? "bg-emerald-500" : "bg-destructive"
            )}
          />
          <span
            className={cn(
              "text-xs font-medium",
              ok
                ? "text-emerald-600 dark:text-emerald-400"
                : "text-destructive"
            )}
          >
            {ok ? "Online" : "Down"}
          </span>
        </div>
      )}
    </div>
  );
}

export function PlatformHealthCard() {
  const [health, setHealth] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [refreshNonce, setRefreshNonce] = useState(0);

  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "";

  // Subscribe to /health — re-runs on manual refresh (refreshNonce bump)
  // and on a 30s interval. All setState calls happen inside async callbacks
  // (responses to the external fetch), which the rule allows.
  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const res = await fetch(`${apiUrl}/health`, { credentials: "include" });
        const data = (await res.json()) as HealthData;
        if (!active) return;
        setHealth(data);
        setLastChecked(new Date());
      } catch {
        if (!active) return;
        setHealth(null);
      } finally {
        if (active) setLoading(false);
      }
    }

    void load();
    const id = setInterval(load, 30_000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [apiUrl, refreshNonce]);

  const triggerRefresh = () => {
    setLoading(true);
    setRefreshNonce((n) => n + 1);
  };

  const overallOk = health?.status === "healthy";

  return (
    <section
      aria-labelledby="platform-health-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2
            id="platform-health-heading"
            className="text-sm font-semibold tracking-tight"
          >
            Platform health
          </h2>
          {lastChecked ? (
            <p className="mt-0.5 text-xs text-muted-foreground">
              Last checked {lastChecked.toLocaleTimeString()}
            </p>
          ) : (
            <p className="mt-0.5 text-xs text-muted-foreground">Checking...</p>
          )}
        </div>
        <button
          type="button"
          onClick={triggerRefresh}
          disabled={loading}
          className="shrink-0 rounded-md px-2 py-1 text-xs text-muted-foreground transition hover:bg-muted hover:text-foreground disabled:opacity-40"
        >
          Refresh
        </button>
      </div>

      <div className="mt-3 divide-y divide-border">
        {SERVICES.map((s) => (
          <ServiceRow
            key={s.key}
            label={s.label}
            ok={health?.checks[s.key] ?? false}
            loading={loading}
          />
        ))}
      </div>

      {!loading && health ? (
        <p
          className={cn(
            "mt-3 text-xs font-medium",
            overallOk
              ? "text-emerald-600 dark:text-emerald-400"
              : "text-amber-600 dark:text-amber-400"
          )}
        >
          {overallOk
            ? "All systems operational"
            : "Degraded — check services above"}
        </p>
      ) : null}

    </section>
  );
}

