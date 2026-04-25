"use client";

import { Users, UserCheck, UserMinus, Trash2 } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { useAdminUsersQuery } from "@/features/admin/queries";

interface KpiCardProps {
  icon: LucideIcon;
  label: string;
  value: number | undefined;
  loading: boolean;
}

function KpiCard({ icon: Icon, label, value, loading }: KpiCardProps) {
  return (
    <div className="flex items-center gap-3 rounded-lg border border-border/60 bg-card px-4 py-3">
      <div className="rounded-md bg-muted/40 p-2 text-muted-foreground">
        <Icon className="size-4" aria-hidden />
      </div>
      <div className="min-w-0">
        <div className="text-[11px] uppercase tracking-wider text-muted-foreground">
          {label}
        </div>
        <div className="text-lg font-semibold tabular-nums">
          {loading ? (
            <span className="inline-block h-5 w-10 animate-pulse rounded bg-muted/50" />
          ) : (
            (value ?? 0).toLocaleString()
          )}
        </div>
      </div>
    </div>
  );
}

/**
 * Lightweight KPI strip for the /users page. Each card reuses the `list_users`
 * endpoint with `page_size=1` so we only ever pay for the count, and the
 * shared query cache de-duplicates if the filter strings overlap with the
 * main table query.
 */
export function UsersKpiStrip() {
  const total = useAdminUsersQuery("page_size=1");
  const active = useAdminUsersQuery("page_size=1&is_active=true");
  const inactive = useAdminUsersQuery("page_size=1&is_active=false");
  const deleted = useAdminUsersQuery("page_size=1&deleted_only=true");

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <KpiCard
        icon={Users}
        label="Total"
        value={total.data?.total}
        loading={total.isLoading}
      />
      <KpiCard
        icon={UserCheck}
        label="Active"
        value={active.data?.total}
        loading={active.isLoading}
      />
      <KpiCard
        icon={UserMinus}
        label="Inactive"
        value={inactive.data?.total}
        loading={inactive.isLoading}
      />
      <KpiCard
        icon={Trash2}
        label="Deleted"
        value={deleted.data?.total}
        loading={deleted.isLoading}
      />
    </div>
  );
}
