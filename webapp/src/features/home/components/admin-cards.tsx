"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, Sparkles, Users } from "lucide-react";

import type { UserRole } from "@/types";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import { useAgentProfilesQuery } from "@/features/studio/agents/queries";
import { HUB_AGENTS } from "@/features/home/lib/selected-agents";
import { cn } from "@/lib/utils";

// Agent availability at a glance plus role-aware quick links into the admin
// surfaces. No analytics calls — admins go to /admin for that.
interface AdminCommandCardProps {
  role: UserRole;
}

export function AdminCommandCard({ role }: AdminCommandCardProps) {
  const { data, isLoading } = useAgentProfilesQuery();

  // Build status entries in the same order as the home grid (HUB_AGENTS) so
  // the dots line up visually with the agent cards above.
  const profiles = data?.agents ?? [];
  const byName = new Map(profiles.map((p) => [p.name, p]));
  const statuses = HUB_AGENTS.map((name) => ({
    name,
    enabled: byName.get(name)?.enabled ?? true,
    meta: AGENT_META[name],
  }));
  const enabledCount = statuses.filter((s) => s.enabled).length;
  const totalCount = statuses.length;

  return (
    <section
      aria-labelledby="admin-command-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <div className="flex items-center justify-between">
        <h2 id="admin-command-heading" className="text-sm font-semibold tracking-tight">
          Admin command
        </h2>
        <Link
          href="/admin"
          className="text-xs font-medium text-primary hover:underline"
        >
          Open admin
        </Link>
      </div>

      {/* Agent status row */}
      <div className="mt-4 rounded-lg border border-border/60 bg-background/40 p-3">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sparkles aria-hidden="true" className="h-3.5 w-3.5 text-muted-foreground" />
            <span className="text-xs font-medium text-muted-foreground">
              Agent status
            </span>
          </div>
          <span className="text-xs tabular-nums text-muted-foreground">
            {isLoading ? "—" : `${enabledCount}/${totalCount} active`}
          </span>
        </div>
        <ul className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
          {statuses.map((s) => (
            <li key={s.name} className="flex items-center gap-1.5 text-xs">
              <span
                aria-hidden="true"
                className={cn(
                  "h-2 w-2 rounded-full",
                  s.enabled ? "bg-emerald-500" : "bg-amber-500"
                )}
              />
              <span className={cn(s.enabled ? "" : "text-muted-foreground")}>
                {s.meta.firstName}
              </span>
            </li>
          ))}
        </ul>
      </div>

      {/* Quick action shortcuts */}
      <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
        <QuickLink
          href="/users"
          icon={<Users className="h-3.5 w-3.5" aria-hidden="true" />}
          label="Manage users"
          description="Roles, status, verification"
        />
        <QuickLink
          href="/studio/agents"
          icon={<Sparkles className="h-3.5 w-3.5" aria-hidden="true" />}
          label="Agent studio"
          description="Pause or configure agents"
        />
        {role === "super_admin" ? (
          <QuickLink
            href="/roles"
            icon={<ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />}
            label="Roles"
            description="Promote and demote members"
            wide
          />
        ) : null}
      </div>
    </section>
  );
}

function QuickLink({
  href,
  icon,
  label,
  description,
  wide,
}: {
  href: string;
  icon: React.ReactNode;
  label: string;
  description: string;
  wide?: boolean;
}) {
  return (
    <Link
      href={href}
      className={cn(
        "group flex items-center justify-between gap-3 rounded-lg border border-border/60 bg-background/40 p-3",
        "transition-colors hover:bg-accent/40",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        wide ? "sm:col-span-2" : ""
      )}
    >
      <div className="flex items-center gap-2 min-w-0">
        <div className="rounded-md bg-primary/5 p-1.5 text-primary">{icon}</div>
        <div className="min-w-0">
          <p className="text-xs font-semibold leading-tight">{label}</p>
          <p className="truncate text-[11px] leading-tight text-muted-foreground">
            {description}
          </p>
        </div>
      </div>
      <ArrowRight
        aria-hidden="true"
        className="h-3.5 w-3.5 shrink-0 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100"
      />
    </Link>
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

