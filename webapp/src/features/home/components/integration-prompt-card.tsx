"use client";

import Link from "next/link";
import { Plug, ArrowRight } from "lucide-react";

import { useIntegrationsQuery } from "@/features/integrations/queries";
import { cn } from "@/lib/utils";

// User-tier prompt that surfaces when the user has zero connected integrations.
// Goal: drive adoption without being intrusive. Renders nothing while the
// query is loading or once any integration is connected.
export function IntegrationPromptCard() {
  const { data, isLoading } = useIntegrationsQuery();

  if (isLoading) return null;
  const integrations = data?.integrations ?? [];
  const anyConnected = integrations.some((i) => i.connection.connected);
  if (anyConnected) return null;
  if (integrations.length === 0) return null;

  return (
    <Link
      href="/studio/integrations"
      className={cn(
        "group flex items-center justify-between gap-4 rounded-xl border border-dashed border-border bg-card p-5",
        "transition-colors hover:border-primary/40 hover:bg-accent/30",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      )}
    >
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-primary/5 p-2 text-primary">
          <Plug className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0">
          <p className="text-sm font-semibold">Connect your tools</p>
          <p className="text-xs text-muted-foreground">
            Link HubSpot, Jira, or LinkedIn so your agents can act on real data.
          </p>
        </div>
      </div>
      <ArrowRight
        aria-hidden="true"
        className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5"
      />
    </Link>
  );
}
