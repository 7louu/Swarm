"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import {
  Activity,
  ClipboardList,
  FileText,
  MessagesSquare,
  Users,
  Wrench,
} from "lucide-react";

import { AdminPageShell } from "@/features/admin/components/admin-page-shell";
import { ArtifactsChart } from "@/features/admin/components/artifacts-chart";
import { KpiCard } from "@/features/admin/components/kpi-card";
import { MessagesChart } from "@/features/admin/components/messages-chart";
import { ToolsChart } from "@/features/admin/components/tools-chart";
import { WindowToggle } from "@/features/admin/components/window-toggle";
import {
  useAnalyticsOverviewQuery,
  useArtifactsAnalyticsQuery,
  useMessagesAnalyticsQuery,
  useToolsAnalyticsQuery,
} from "@/features/admin/queries";
import type { AnalyticsWindow } from "@/features/admin/types";

function AnalyticsBody() {
  const searchParams = useSearchParams();
  const raw = searchParams.get("window");
  const window: AnalyticsWindow = raw === "30d" ? "30d" : "7d";

  const overview = useAnalyticsOverviewQuery();
  const messages = useMessagesAnalyticsQuery(window);
  const tools = useToolsAnalyticsQuery(window);
  const artifacts = useArtifactsAnalyticsQuery();

  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          label="Users total"
          value={overview.data?.users_total ?? 0}
          accent="var(--agent-router)"
          icon={<Users className="h-4 w-4" />}
          loading={overview.isLoading}
        />
        <KpiCard
          label="Active 7d"
          value={overview.data?.users_active_7d ?? 0}
          accent="var(--agent-sales)"
          icon={<Activity className="h-4 w-4" />}
          loading={overview.isLoading}
        />
        <KpiCard
          label="Messages 7d"
          value={overview.data?.messages_7d ?? 0}
          accent="var(--agent-tech)"
          icon={<MessagesSquare className="h-4 w-4" />}
          loading={overview.isLoading}
        />
        <KpiCard
          label="Tool calls 7d"
          value={overview.data?.tool_calls_7d ?? 0}
          accent="var(--agent-pm)"
          icon={<Wrench className="h-4 w-4" />}
          loading={overview.isLoading}
        />
        <KpiCard
          label="Open tickets"
          value={overview.data?.open_tickets ?? 0}
          accent="var(--agent-marketing)"
          icon={<ClipboardList className="h-4 w-4" />}
          loading={overview.isLoading}
        />
        <KpiCard
          label="Pending drafts"
          value={overview.data?.pending_drafts ?? 0}
          accent="var(--primary)"
          icon={<FileText className="h-4 w-4" />}
          loading={overview.isLoading}
        />
      </div>

      <MessagesChart data={messages.data} loading={messages.isLoading} />

      <div className="grid gap-4 lg:grid-cols-2">
        <ToolsChart data={tools.data} loading={tools.isLoading} />
        <ArtifactsChart data={artifacts.data} loading={artifacts.isLoading} />
      </div>
    </div>
  );
}

function WindowToggleFromParams() {
  const searchParams = useSearchParams();
  const raw = searchParams.get("window");
  const window: AnalyticsWindow = raw === "30d" ? "30d" : "7d";
  return <WindowToggle value={window} />;
}

export default function AdminDashboardPage() {
  return (
    <AdminPageShell
      title="Overview"
      subtitle="Platform-wide usage and team activity."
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
