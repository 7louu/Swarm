"use client";

import { AdminPageShell } from "@/features/admin/components/admin-page-shell";
import { AgentFlagCard } from "@/features/platform/components/agent-flag-card";
import { useFeatureFlagsQuery } from "@/features/platform/queries";

const FLAG_ORDER = [
  "agent_tech_support",
  "agent_sales",
  "agent_project_manager",
  "agent_marketing",
] as const;

export default function FeatureFlagsPage() {
  const { data, isLoading, isError, refetch } = useFeatureFlagsQuery();

  const orderedFlags = data
    ? [...data.flags].sort(
        (a, b) => FLAG_ORDER.indexOf(a.key) - FLAG_ORDER.indexOf(b.key),
      )
    : [];

  return (
    <AdminPageShell
      title="Feature flags"
      subtitle="Disable individual agents platform-wide. While off, the router replies with an unavailable message instead of handing off."
    >
      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {FLAG_ORDER.map((key) => (
            <div
              key={key}
              className="h-36 animate-pulse rounded-xl bg-card ring-1 ring-foreground/10"
            />
          ))}
        </div>
      ) : isError ? (
        <div className="rounded-lg border border-border/60 bg-card p-6 text-center">
          <p className="font-heading text-base font-medium">
            Could not load feature flags.
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            Check your connection and try again.
          </p>
          <button
            type="button"
            onClick={() => refetch()}
            className="mt-4 text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            Retry
          </button>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {orderedFlags.map((flag) => (
            <AgentFlagCard key={flag.key} flag={flag} />
          ))}
        </div>
      )}
    </AdminPageShell>
  );
}
