"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { AlertTriangle } from "lucide-react";

import { AdminPageShell } from "@/features/admin/components/admin-page-shell";
import { GrowthKpiGrid } from "@/features/admin/components/growth-kpi-grid";
import { IntegrationAdoptionChart } from "@/features/admin/components/integration-adoption-chart";
import { KpiCard } from "@/features/admin/components/kpi-card";
import { MessagesChart } from "@/features/admin/components/messages-chart";
import { ToolsChart } from "@/features/admin/components/tools-chart";
import { WindowToggle } from "@/features/admin/components/window-toggle";
import {
  useAnalyticsOverviewQuery,
  useMessagesAnalyticsQuery,
  useToolsAnalyticsQuery,
} from "@/features/admin/queries";
import type { AnalyticsWindow } from "@/features/admin/types";

function resolveWindow(raw: string | null): AnalyticsWindow {
  if (raw === "30d") return "30d";
  if (raw === "90d") return "90d";
  return "7d";
}

function AnalyticsBody() {
  const searchParams = useSearchParams();
  const window = resolveWindow(searchParams.get("window"));

  const overview = useAnalyticsOverviewQuery();
  const messages = useMessagesAnalyticsQuery(window);
  const tools = useToolsAnalyticsQuery(window);

  const errorRate = overview.data?.tool_error_rate ?? 0;

  return (
    <div className="space-y-8">
      <section className="space-y-3">
        <header className="flex items-baseline justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Platform growth
          </h2>
        </header>
        <GrowthKpiGrid data={overview.data} loading={overview.isLoading} />
      </section>

      <section className="space-y-3">
        <header className="flex items-baseline justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Reliability and adoption
          </h2>
        </header>
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
          <KpiCard
            label="Tool error rate 7d"
            value={`${(errorRate * 100).toFixed(1)}%`}
            hint="1 - (success / total)"
            accent={errorRate > 0.1 ? "var(--destructive)" : "var(--agent-sales)"}
            icon={<AlertTriangle className="h-4 w-4" />}
            loading={overview.isLoading}
          />
          <IntegrationAdoptionChart
            data={overview.data?.integration_adoption}
            loading={overview.isLoading}
          />
        </div>
      </section>

      <section className="space-y-3">
        <MessagesChart data={messages.data} loading={messages.isLoading} />
        <ToolsChart data={tools.data} loading={tools.isLoading} />
      </section>
    </div>
  );
}

function WindowToggleFromParams() {
  const searchParams = useSearchParams();
  const window = resolveWindow(searchParams.get("window"));
  return <WindowToggle value={window} />;
}

export default function AdminDashboardPage() {
  return (
    <AdminPageShell
      title="Overview"
      subtitle="Platform-wide usage, reliability, and integration adoption."
      actions={
        <Suspense fallback={null}>
          <WindowToggleFromParams />
        </Suspense>
      }
    >
      <Suspense fallback={null}>
        <AnalyticsBody />
      </Suspense>
    </AdminPageShell>
  );
}
