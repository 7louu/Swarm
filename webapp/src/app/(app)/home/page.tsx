"use client";

import { useEffect } from "react";
import { useAuth } from "@/hooks/use-auth";
import { AgentQuickStartGrid } from "@/features/home/components/agent-quick-start-grid";
import { RecentSessionsCard } from "@/features/home/components/recent-sessions-card";
import {
  PlatformHealthCard,
  TeamOverviewCard,
} from "@/features/home/components/admin-cards";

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

  const displayName = user?.display_name?.split(" ")[0] ?? "there";
  const isAdminOrSuper = user?.role === "admin" || user?.role === "super_admin";
  const isSuper = user?.role === "super_admin";

  return (
    <div className="mx-auto w-full max-w-6xl space-y-8 p-6 md:p-10">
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

      <section aria-labelledby="agents-heading" className="space-y-3">
        <h2
          id="agents-heading"
          className="text-sm font-semibold tracking-tight"
        >
          Your agents
        </h2>
        <AgentQuickStartGrid primaryUseCase={user?.primary_use_case ?? null} />
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <RecentSessionsCard />
        {isAdminOrSuper ? <TeamOverviewCard /> : null}
      </div>

      {isSuper ? <PlatformHealthCard /> : null}
    </div>
  );
}

