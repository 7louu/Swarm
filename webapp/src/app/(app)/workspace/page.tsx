"use client";

import Link from "next/link";
import {
  Inbox,
  Target,
  Layers,
  FileText,
  CalendarClock,
  ArrowRight,
  type LucideIcon,
} from "lucide-react";

import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { WorkspaceHeader } from "@/features/workspace/components/workspace-header";
import {
  useWorkspaceCounts,
  type WorkspaceSection,
} from "@/features/workspace/hooks/use-workspace-counts";

interface SectionCard {
  section: WorkspaceSection;
  href: string;
  label: string;
  description: string;
  icon: LucideIcon;
}

const CARDS: SectionCard[] = [
  {
    section: "tickets",
    href: "/workspace/tickets",
    label: "Tickets",
    description: "Support requests routed by the tech agent.",
    icon: Inbox,
  },
  {
    section: "leads",
    href: "/workspace/leads",
    label: "Leads",
    description: "Prospects captured by the sales agent.",
    icon: Target,
  },
  {
    section: "projects",
    href: "/workspace/projects",
    label: "Projects",
    description: "Projects and their tasks.",
    icon: Layers,
  },
  {
    section: "drafts",
    href: "/workspace/drafts",
    label: "Drafts",
    description: "Content pending review.",
    icon: FileText,
  },
  {
    section: "events",
    href: "/workspace/automation/runs",
    label: "Runs",
    description: "Automated runs and scheduled activity.",
    icon: CalendarClock,
  },
];

export default function WorkspaceOverviewPage() {
  const { data, isLoading } = useWorkspaceCounts();

  return (
    <div className="flex h-full flex-col">
      <WorkspaceHeader
        title="Workspace"
        subtitle="Everything the agents have captured for you, in one place."
        hideDensityToggle
      />
      <div className="px-5 py-6 md:px-8 md:py-8">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {CARDS.map((card, index) => {
            const Icon = card.icon;
            const count = data?.[card.section];
            return (
              <Link
                key={card.section}
                href={card.href}
                style={{ animationDelay: `${index * 40}ms` }}
                className={cn(
                  "group relative flex flex-col gap-3 rounded-2xl border border-border/60 bg-card p-5",
                  "shadow-[0px_4px_12px_rgba(26,26,30,0.04)] transition-all",
                  "hover:-translate-y-0.5 hover:border-border hover:shadow-[0px_8px_20px_rgba(26,26,30,0.06)]",
                  "animate-in fade-in-0 slide-in-from-bottom-2 duration-300 motion-reduce:animate-none"
                )}
              >
                <div className="flex items-center justify-between">
                  <div className="rounded-lg bg-primary/5 p-2 text-primary">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <ArrowRight
                    aria-hidden="true"
                    className="h-4 w-4 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100"
                  />
                </div>
                <div className="space-y-1">
                  <div className="flex items-baseline gap-2">
                    <span className="font-heading text-2xl font-semibold tabular-nums">
                      {isLoading ? (
                        <Skeleton className="inline-block h-7 w-10 align-middle" />
                      ) : count === null || count === undefined ? (
                        "-"
                      ) : (
                        count
                      )}
                    </span>
                    <span className="text-sm font-medium text-muted-foreground">
                      {card.label}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {card.description}
                  </p>
                </div>
              </Link>
            );
          })}
        </div>
      </div>
    </div>
  );
}
