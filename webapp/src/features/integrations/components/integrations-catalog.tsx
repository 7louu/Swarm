"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { Skeleton } from "@/components/ui/skeleton";

import { useIntegrationsQuery } from "../queries";
import {
  CATEGORY_LABEL,
  CATEGORY_ORDER,
  getProviderMeta,
  type IntegrationCategory,
} from "../lib/providers";
import { IntegrationCard } from "./integration-card";

export function IntegrationsCatalog() {
  const { data, isLoading, isError } = useIntegrationsQuery();
  const searchParams = useSearchParams();
  const router = useRouter();

  // Surface a lightweight banner when returning from a successful OAuth flow.
  const connectedId = searchParams.get("connected");
  const connectedName = connectedId
    ? getProviderMeta(connectedId)?.name ?? null
    : null;
  const [bannerVisible, setBannerVisible] = useState(false);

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
    setBannerVisible(true);
    const el = document.getElementById(`integration-${connectedId}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    // Auto-dismiss the banner after 4s and strip the query param so a
    // page refresh doesn't re-trigger it.
    const t = window.setTimeout(() => {
      setBannerVisible(false);
      router.replace("/studio/integrations", { scroll: false });
    }, 4000);
    return () => window.clearTimeout(t);
  }, [connectedId, router]);

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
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

  let animIndex = 0;

  return (
    <div className="flex flex-col gap-6">
      {connectedId && bannerVisible ? (
        <div
          role="status"
          className="rounded-lg border border-emerald-500/40 bg-emerald-500/5 px-4 py-3 text-sm text-emerald-700 animate-in fade-in-0 slide-in-from-top-2 duration-300 dark:text-emerald-400"
        >
          {connectedName
            ? `${connectedName} connected successfully. You can now publish from Swarm.`
            : "Connected successfully. You can now publish from Swarm."}
        </div>
      ) : null}

      {CATEGORY_ORDER.map((category) => {
        const items = grouped[category];
        if (!items || items.length === 0) return null;
        return (
          <section key={category} className="flex flex-col gap-3">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {CATEGORY_LABEL[category]}
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {items.map((integration) => {
                const delay = animIndex++ * 40;
                return (
                  <div
                    key={integration.id}
                    id={`integration-${integration.id}`}
                    style={{ animationDelay: `${delay}ms` }}
                    className="flex animate-in fade-in-0 slide-in-from-bottom-2 duration-300 [animation-fill-mode:backwards] motion-reduce:animate-none"
                  >
                    <IntegrationCard integration={integration} />
                  </div>
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
}
