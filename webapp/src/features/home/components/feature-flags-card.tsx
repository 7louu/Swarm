"use client";

import Link from "next/link";
import { Flag, ArrowRight } from "lucide-react";

import { useFeatureFlagsQuery } from "@/features/super/queries";
import { Skeleton } from "@/components/ui/skeleton";

// Super-admin governance card. Shows N/M feature flags currently enabled and
// links to the flags page. Useful at-a-glance signal of what's gated.
export function FeatureFlagsCard() {
  const { data, isLoading } = useFeatureFlagsQuery();

  const flags = data?.flags ?? [];
  const total = flags.length;
  const enabled = flags.filter((f) => f.enabled).length;

  return (
    <Link
      href="/flags"
      className="group flex items-center justify-between gap-4 rounded-xl border border-border bg-card p-5 transition-colors hover:bg-accent/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-primary/5 p-2 text-primary">
          <Flag className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0">
          <p className="text-sm font-semibold">Feature flags</p>
          {isLoading ? (
            <Skeleton className="mt-1 h-3 w-24" />
          ) : (
            <p className="text-xs text-muted-foreground">
              <span className="font-medium tabular-nums text-foreground">
                {enabled}
              </span>{" "}
              of {total} enabled
            </p>
          )}
        </div>
      </div>
      <ArrowRight
        aria-hidden="true"
        className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5"
      />
    </Link>
  );
}
