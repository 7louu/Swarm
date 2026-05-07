"use client";

import { useEffect, useSyncExternalStore } from "react";
import { useAuth } from "@/hooks/use-auth";
import { AgentHeroSection } from "@/features/home/components/agent-hero-section";
import { AgentQuickStartGrid } from "@/features/home/components/agent-quick-start-grid";
import { RecentSessionsCard } from "@/features/home/components/recent-sessions-card";
import {
  AdminCommandCard,
  PlatformHealthCard,
} from "@/features/home/components/admin-cards";
import { WorkspaceSnapshotCard } from "@/features/home/components/workspace-snapshot-card";
import { PendingApprovalsNudge } from "@/features/home/components/pending-approvals-nudge";
import { IntegrationPromptCard } from "@/features/home/components/integration-prompt-card";
import { PersonalStatsStrip } from "@/features/home/components/personal-stats-strip";
import { RecentSignupsCard } from "@/features/home/components/recent-signups-card";
import { PendingVerificationNudge } from "@/features/home/components/pending-verification-nudge";
import { FeatureFlagsCard } from "@/features/home/components/feature-flags-card";
import {
  HUB_AGENTS,
  deriveSelectedAgents,
} from "@/features/home/lib/selected-agents";

// Stable no-op subscriber for useSyncExternalStore: `mounted` flips from
// false (SSR / first client render) to true after hydration and never changes
// again, so there is nothing to subscribe to.
function subscribeNoop() {
  return () => {};
}

// Client component so role-specific cards appear correctly even when the SSR
// /me fetch fails — useAuth() refreshes on mount if user is missing.
export default function HomePage() {
  const { user, refresh } = useAuth();

  useEffect(() => {
    if (!user) {
      void refresh();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Selected-agent highlights depend on sessionStorage (client-only). Gate
  // them behind a mounted flag so SSR and the first client render match.
  const mounted = useSyncExternalStore(
    subscribeNoop,
    () => true,
    () => false
  );

  const displayName = user?.display_name?.split(" ")[0] ?? "there";
  const isAdminOrSuper = user?.role === "admin" || user?.role === "super_admin";
  const isSuper = user?.role === "super_admin";

  const selectedAgents = mounted
    ? deriveSelectedAgents(user?.primary_use_case ?? null)
    : new Set<string>();
  const heroAgents = HUB_AGENTS.filter((a) => selectedAgents.has(a));
  // Hide the hero when every agent is "selected" or when none are — in both
  // cases the user has no specific focus, so the plain grid is the best UX.
  const showHero = heroAgents.length > 0 && heroAgents.length < HUB_AGENTS.length;

  return (
    <div className="mx-auto w-full max-w-6xl space-y-8 p-6 pt-24 md:p-10 md:pt-28">
      <header className="space-y-2">
        {user ? (
          <p className="text-sm font-medium text-muted-foreground">
            Welcome back, {displayName}.
          </p>
        ) : null}
        <h1 className="font-heading text-3xl font-semibold tracking-tight md:text-4xl">
          Your AI team is ready.
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          Talk to any of your four specialists to get work done, or jump back
          into a recent conversation.
        </p>
      </header>

      {showHero ? <AgentHeroSection agents={heroAgents} /> : null}

      <section aria-labelledby="agents-heading" className="space-y-3">
        <h2
          id="agents-heading"
          className="text-sm font-semibold tracking-tight"
        >
          {showHero ? "Your full team" : "Your agents"}
        </h2>
        <AgentQuickStartGrid
          primaryUseCase={user?.primary_use_case ?? null}
          selectedAgents={selectedAgents as Set<import("@/types").AgentName>}
          mounted={mounted}
        />
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <RecentSessionsCard />
        <WorkspaceSnapshotCard />
      </div>

      {/* Nudges: only render when actionable; each component self-hides. */}
      <PendingApprovalsNudge />
      {isAdminOrSuper ? <PendingVerificationNudge /> : null}

      <PersonalStatsStrip />

      <IntegrationPromptCard />

      {isAdminOrSuper && user ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <AdminCommandCard role={user.role} />
          <RecentSignupsCard />
        </div>
      ) : null}

      {isSuper ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <PlatformHealthCard />
          <FeatureFlagsCard />
        </div>
      ) : null}
    </div>
  );
}

