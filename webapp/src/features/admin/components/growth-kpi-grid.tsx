"use client";

import {
  Activity,
  CalendarDays,
  CalendarRange,
  Radio,
  UserPlus,
  Users,
} from "lucide-react";

import { KpiCard } from "@/features/admin/components/kpi-card";
import type { AnalyticsOverview } from "@/features/admin/types";

interface GrowthKpiGridProps {
  data: AnalyticsOverview | undefined;
  loading?: boolean;
}

export function GrowthKpiGrid({ data, loading }: GrowthKpiGridProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <KpiCard
        label="Users total"
        value={data?.users_total ?? 0}
        accent="var(--agent-router)"
        icon={<Users className="h-4 w-4" />}
        loading={loading}
      />
      <KpiCard
        label="New users 7d"
        value={data?.new_users_7d ?? 0}
        accent="var(--agent-sales)"
        icon={<UserPlus className="h-4 w-4" />}
        loading={loading}
      />
      <KpiCard
        label="Active sessions"
        value={data?.active_sessions ?? 0}
        accent="var(--primary)"
        icon={<Radio className="h-4 w-4" />}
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
      <KpiCard
        label="Weekly active users"
        value={data?.wau ?? 0}
        hint="Distinct users 7d"
        accent="var(--agent-pm)"
        icon={<CalendarDays className="h-4 w-4" />}
        loading={loading}
      />
      <KpiCard
        label="Monthly active users"
        value={data?.mau ?? 0}
        hint="Distinct users 30d"
        accent="var(--agent-marketing)"
        icon={<CalendarRange className="h-4 w-4" />}
        loading={loading}
      />
    </div>
  );
}
