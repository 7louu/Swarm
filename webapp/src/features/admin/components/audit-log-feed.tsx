"use client";

import { useMemo } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { useAuditLogQuery } from "@/features/admin/queries";
import type { AuditLogEntry } from "@/features/admin/types";
import { humanize } from "@/features/workspace/lib/utils";

const ACTION_OPTIONS: { value: string; label: string }[] = [
  { value: "", label: "All actions" },
  { value: "user.role_change", label: "Role change" },
  { value: "user.deactivate", label: "Deactivate" },
  { value: "user.reactivate", label: "Reactivate" },
  { value: "user.soft_delete", label: "Delete" },
  { value: "user.resend_verification", label: "Resend verification" },
  { value: "flag.toggle", label: "Feature flag toggle" },
];

const PAGE_SIZE = 25;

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
            {ACTION_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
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
        <p className="px-4 py-6 text-center text-sm text-muted-foreground">
          No audit events yet.
        </p>
      ) : (
        <ul className="divide-y divide-border/60">
          {data.items.map((entry) => (
            <li key={entry.id} className="px-4 py-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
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
                  className="shrink-0 text-xs tabular-nums text-muted-foreground"
                >
                  {formatTimestamp(entry.created_at)}
                </time>
              </div>
            </li>
          ))}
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
