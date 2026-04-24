"use client";

import { useEffect, useMemo, useRef } from "react";
import { useSearchParams } from "next/navigation";

import { Skeleton } from "@/components/ui/skeleton";

import { useIntegrationsQuery } from "../queries";
import {
  CATEGORY_LABEL,
  CATEGORY_ORDER,
  type IntegrationCategory,
} from "../lib/providers";
import { IntegrationCard } from "./integration-card";

export function IntegrationsCatalog() {
  const { data, isLoading, isError } = useIntegrationsQuery();
  const searchParams = useSearchParams();

  // Surface a lightweight banner when returning from a successful OAuth flow.
  const connectedId = searchParams.get("connected");

  const grouped = useMemo(() => {
    const groups: Record<IntegrationCategory, typeof data extends undefined
      ? never
      : NonNullable<typeof data>["integrations"]> = {
      social: [],
      communication: [],
      crm: [],
      productivity: [],
      calendar: [],
    };
    if (!data) return groups;
    for (const integration of data.integrations) {
      groups[integration.category].push(integration);
    }
    return groups;
  }, [data]);

  // Scroll-to-anchor behavior: after a successful OAuth return, focus the
  // corresponding card so the connected status is immediately visible.
  const bannerShownRef = useRef(false);
  useEffect(() => {
    if (!connectedId || bannerShownRef.current) return;
    bannerShownRef.current = true;
    const el = document.getElementById(`integration-${connectedId}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [connectedId]);

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-48 rounded-xl" />
        ))}
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-lg border border-destructive/50 bg-destructive/5 p-4 text-sm text-destructive">
        Could not load integrations. Please refresh the page.
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      {connectedId ? (
        <div
          role="status"
          className="rounded-lg border border-emerald-500/40 bg-emerald-500/5 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-400"
        >
          Connected successfully. You can now publish from Swarm.
        </div>
      ) : null}

      {CATEGORY_ORDER.map((category) => {
        const items = grouped[category];
        if (!items || items.length === 0) return null;
        return (
          <section key={category} className="flex flex-col gap-3">
            <h2 className="text-sm font-medium uppercase tracking-wide text-muted-foreground">
              {CATEGORY_LABEL[category]}
            </h2>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {items.map((integration) => (
                <div
                  key={integration.id}
                  id={`integration-${integration.id}`}
                >
                  <IntegrationCard integration={integration} />
                </div>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
