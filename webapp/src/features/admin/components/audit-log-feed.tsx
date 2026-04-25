"use client";

import { useMemo } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import {
  useAuditActionsQuery,
  useAuditLogQuery,
} from "@/features/admin/queries";
import type { AuditLogEntry } from "@/features/admin/types";
import { humanize } from "@/features/workspace/lib/utils";
import {
  Activity,
  Flag,
  MailCheck,
  RotateCcw,
  ShieldCheck,
  Trash2,
  UserCog,
  UserX,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

const PAGE_SIZE = 25;

const ACTION_LABEL_OVERRIDES: Record<string, string> = {
  "user.role_change": "Role change",
  "user.deactivate": "Deactivate",
  "user.reactivate": "Reactivate",
  "user.soft_delete": "Delete",
  "user.restore": "Restore",
  "user.resend_verification": "Resend verification",
  "flag.toggle": "Feature flag toggle",
};

function actionLabel(value: string): string {
  return ACTION_LABEL_OVERRIDES[value] ?? humanize(value.replace(/\./g, " "));
}

const ACTION_VISUAL: Record<string, { icon: LucideIcon; tone: string }> = {
  "user.role_change": { icon: UserCog, tone: "border-l-indigo-500" },
  "user.deactivate": { icon: UserX, tone: "border-l-amber-500" },
  "user.reactivate": { icon: ShieldCheck, tone: "border-l-emerald-500" },
  "user.soft_delete": { icon: Trash2, tone: "border-l-destructive" },
  "user.restore": { icon: RotateCcw, tone: "border-l-emerald-500" },
  "user.resend_verification": { icon: MailCheck, tone: "border-l-sky-500" },
  "flag.toggle": { icon: Flag, tone: "border-l-violet-500" },
};

function visualFor(action: string): { icon: LucideIcon; tone: string } {
  return ACTION_VISUAL[action] ?? { icon: Activity, tone: "border-l-border" };
}

const RELATIVE_UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["year", 60 * 60 * 24 * 365],
  ["month", 60 * 60 * 24 * 30],
  ["week", 60 * 60 * 24 * 7],
  ["day", 60 * 60 * 24],
  ["hour", 60 * 60],
  ["minute", 60],
  ["second", 1],
];

function formatRelative(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const diffSec = Math.round((d.getTime() - Date.now()) / 1000);
  const fmt = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  for (const [unit, secs] of RELATIVE_UNITS) {
    if (Math.abs(diffSec) >= secs || unit === "second") {
      return fmt.format(Math.round(diffSec / secs), unit);
    }
  }
  return iso;
}

function formatTimestamp(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function summarize(entry: AuditLogEntry): string {
  const meta = entry.metadata ?? {};
  switch (entry.action) {
    case "user.role_change": {
      const from = typeof meta.from === "string" ? meta.from : "?";
      const to = typeof meta.to === "string" ? meta.to : "?";
      return `Changed role: ${from} -> ${to}`;
    }
    case "user.deactivate":
      return `Deactivated ${typeof meta.email === "string" ? meta.email : "user"}`;
    case "user.reactivate":
      return `Reactivated ${typeof meta.email === "string" ? meta.email : "user"}`;
    case "user.soft_delete":
      return `Deleted ${typeof meta.email === "string" ? meta.email : "user"}`;
    case "user.restore":
      return `Restored ${typeof meta.email === "string" ? meta.email : "user"}`;
    case "user.resend_verification":
      return `Resent verification to ${typeof meta.email === "string" ? meta.email : "user"}`;
    case "flag.toggle": {
      const key = typeof meta.key === "string" ? meta.key : "flag";
      const enabled = meta.enabled === true ? "enabled" : "disabled";
      return `${humanize(key)} ${enabled}`;
    }
    default:
      return humanize(entry.action.replace(/\./g, " "));
  }
}

export function AuditLogFeed() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const action = searchParams.get("action") ?? "";
  const pageRaw = searchParams.get("page");
  const page = Math.max(1, Number.parseInt(pageRaw ?? "1", 10) || 1);

  const qs = useMemo(() => {
    const params = new URLSearchParams();
    params.set("page", String(page));
    params.set("page_size", String(PAGE_SIZE));
    if (action) params.set("action", action);
    return params.toString();
  }, [page, action]);

  const { data, isLoading, error } = useAuditLogQuery(qs);
  const { data: actionsData } = useAuditActionsQuery();

  const setSearch = (updates: Record<string, string | null>) => {
    const next = new URLSearchParams(searchParams.toString());
    for (const [k, v] of Object.entries(updates)) {
      if (v === null || v === "") next.delete(k);
      else next.set(k, v);
    }
    router.replace(`?${next.toString()}`, { scroll: false });
  };

  const total = data?.total ?? 0;
  const hasMore = data?.has_more ?? false;
  const actions = actionsData?.actions ?? [];

  return (
    <div className="rounded-lg border border-border/60 bg-card">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border/60 px-4 py-3">
        <div>
          <h3 className="text-sm font-semibold">Audit log</h3>
          <p className="text-xs text-muted-foreground">
            Recent admin and super-admin actions.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="audit-action" className="sr-only">
            Filter by action
          </label>
          <select
            id="audit-action"
            value={action}
            onChange={(e) => setSearch({ action: e.target.value, page: "1" })}
            className="rounded-md border border-border/60 bg-background px-2 py-1 text-xs"
          >
            <option value="">All actions</option>
            {actions.map((value) => (
              <option key={value} value={value}>
                {actionLabel(value)}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error ? (
        <p className="px-4 py-6 text-sm text-destructive">
          Failed to load audit log.
        </p>
      ) : isLoading ? (
        <div className="space-y-2 p-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-12 animate-pulse rounded bg-muted/40" />
          ))}
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="flex flex-col items-center gap-2 px-4 py-10 text-center">
          <Activity className="size-6 text-muted-foreground" aria-hidden />
          <p className="text-sm text-muted-foreground">
            No audit events match this filter.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-border/60">
          {data.items.map((entry) => {
            const { icon: Icon, tone } = visualFor(entry.action);
            return (
              <li
                key={entry.id}
                className={`flex items-start gap-3 border-l-2 px-4 py-3 transition-colors hover:bg-muted/30 ${tone}`}
              >
                <Icon
                  className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                  aria-hidden
                />
                <div className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-sm font-medium">{summarize(entry)}</p>
                    <p className="text-xs text-muted-foreground">
                      {entry.actor
                        ? `${entry.actor.display_name ?? entry.actor.email} (${entry.actor.role})`
                        : "System"}
                      {entry.entity_type ? ` - ${entry.entity_type}` : ""}
                    </p>
                  </div>
                  <time
                    dateTime={entry.created_at}
                    title={formatTimestamp(entry.created_at)}
                    className="shrink-0 text-xs tabular-nums text-muted-foreground"
                  >
                    {formatRelative(entry.created_at)}
                  </time>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <div className="flex items-center justify-between border-t border-border/60 px-4 py-2 text-xs text-muted-foreground">
        <span>
          {total === 0
            ? "0 events"
            : `Page ${page} of ${Math.max(1, Math.ceil(total / PAGE_SIZE))} (${total} total)`}
        </span>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setSearch({ page: String(Math.max(1, page - 1)) })}
            disabled={page <= 1}
            className="rounded border border-border/60 px-2 py-1 disabled:opacity-40"
          >
            Previous
          </button>
          <button
            type="button"
            onClick={() => setSearch({ page: String(page + 1) })}
            disabled={!hasMore}
            className="rounded border border-border/60 px-2 py-1 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
