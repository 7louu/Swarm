"use client";

import Link from "next/link";
import { ArrowRight, FileText, CalendarClock, type LucideIcon } from "lucide-react";

import { Skeleton } from "@/components/ui/skeleton";
import { useWorkspaceCounts } from "@/features/workspace/hooks/use-workspace-counts";
import { cn } from "@/lib/utils";

interface SnapshotItem {
  href: string;
  label: string;
  description: string;
  icon: LucideIcon;
  count: number | null | undefined;
}

export function WorkspaceSnapshotCard() {
  const { data, isLoading } = useWorkspaceCounts();

  const items: SnapshotItem[] = [
    {
      href: "/workspace/drafts",
      label: "Drafts",
      description: "Pending review",
      icon: FileText,
      count: data?.drafts,
    },
    {
      href: "/workspace/automation/runs",
      label: "Runs",
      description: "Automation activity",
      icon: CalendarClock,
      count: data?.events,
    },
  ];

  return (
    <section
      aria-labelledby="workspace-snapshot-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <div className="flex items-center justify-between">
        <h2
          id="workspace-snapshot-heading"
          className="text-sm font-semibold tracking-tight"
        >
          Workspace
        </h2>
        <Link
          href="/workspace"
          className="text-xs font-medium text-primary hover:underline"
        >
          Open workspace
        </Link>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "group relative flex flex-col gap-2 rounded-lg border border-border/60 bg-background/40 p-3",
                "transition-colors hover:bg-accent/40 focus-visible:outline-none",
                "focus-visible:ring-2 focus-visible:ring-ring"
              )}
            >
              <div className="flex items-center justify-between">
                <div className="rounded-md bg-primary/5 p-1.5 text-primary">
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                </div>
                <ArrowRight
                  aria-hidden="true"
                  className="h-3.5 w-3.5 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100"
                />
              </div>
              <div className="flex items-baseline gap-1.5">
                <span className="font-heading text-xl font-semibold tabular-nums">
                  {isLoading ? (
                    <Skeleton className="inline-block h-6 w-8 align-middle" />
                  ) : item.count === null || item.count === undefined ? (
                    "-"
                  ) : (
                    item.count
                  )}
                </span>
                <span className="text-xs font-medium text-muted-foreground">
                  {item.label}
                </span>
              </div>
              <p className="text-[11px] text-muted-foreground">
                {item.description}
              </p>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
