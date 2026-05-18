"use client";

import { Activity, UserPlus, Users } from "lucide-react";

import { KpiCard } from "@/features/admin/components/kpi-card";
import type { AnalyticsOverview } from "@/features/admin/types";

interface GrowthKpiGridProps {
  data: AnalyticsOverview | undefined;
  loading?: boolean;
}

export function GrowthKpiGrid({ data, loading }: GrowthKpiGridProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <KpiCard
        label="Users total"
        value={data?.users_total ?? 0}
        accent="var(--agent-router)"
        icon={<Users className="h-4 w-4" />}
        loading={loading}
      />
      <KpiCard
        label="New users"
        value={data?.new_users_7d ?? 0}
        accent="var(--agent-sales)"
        icon={<UserPlus className="h-4 w-4" />}
        loading={loading}
      />
      <KpiCard
        label="Daily active users"
        value={data?.dau ?? 0}
        hint="Distinct users today"
        accent="var(--agent-tech)"
        icon={<Activity className="h-4 w-4" />}
        loading={loading}
      />
    </div>
  );
}
