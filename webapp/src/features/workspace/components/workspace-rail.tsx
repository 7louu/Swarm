"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Inbox,
  Target,
  Layers,
  FileText,
  CalendarClock,
  LayoutGrid,
  type LucideIcon,
} from "lucide-react";

import { cn } from "@/lib/utils";
import {
  useWorkspaceCounts,
  type WorkspaceSection,
} from "@/features/workspace/hooks/use-workspace-counts";

interface RailItem {
  href: string;
  label: string;
  icon: LucideIcon;
  section?: WorkspaceSection;
  exact?: boolean;
}

const ITEMS: RailItem[] = [
  { href: "/workspace", label: "Overview", icon: LayoutGrid, exact: true },
  { href: "/workspace/tickets", label: "Tickets", icon: Inbox, section: "tickets" },
  { href: "/workspace/leads", label: "Leads", icon: Target, section: "leads" },
  {
    href: "/workspace/projects",
    label: "Projects",
    icon: Layers,
    section: "projects",
  },
  { href: "/workspace/drafts", label: "Drafts", icon: FileText, section: "drafts" },
  {
    href: "/workspace/events",
    label: "Events",
    icon: CalendarClock,
    section: "events",
  },
];

function formatCount(n: number | null | undefined) {
  if (n === null || n === undefined) return null;
  if (n >= 1000) return `${Math.floor(n / 100) / 10}k`;
  return String(n);
}

function isActive(pathname: string, item: RailItem) {
  if (item.exact) return pathname === item.href;
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}

export function WorkspaceRail() {
  const pathname = usePathname() ?? "/workspace";
  const onWorkspace = pathname.startsWith("/workspace");
  const { data: counts } = useWorkspaceCounts(onWorkspace);

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        aria-label="Workspace sections"
        className={cn(
          "hidden md:flex md:w-56 md:shrink-0 md:flex-col",
          "border-r border-border/60 bg-muted/40"
        )}
      >
        <nav className="flex flex-col gap-0.5 p-3">
          {ITEMS.map((item) => {
            const active = isActive(pathname, item);
            const Icon = item.icon;
            const count = item.section
              ? formatCount(counts?.[item.section])
              : null;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "group relative flex items-center gap-2.5 rounded-lg px-3 py-2",
                  "text-sm transition-colors",
                  active
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:bg-background/60 hover:text-foreground"
                )}
              >
                {active ? (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-1/2 h-5 w-[2px] -translate-y-1/2 rounded-full bg-primary/70"
                  />
                ) : null}
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="flex-1 truncate">{item.label}</span>
                {count !== null && count !== undefined ? (
                  <span
                    className={cn(
                      "rounded-full px-1.5 py-0.5 text-[10px] font-medium tabular-nums",
                      active
                        ? "bg-muted text-foreground"
                        : "bg-muted/60 text-muted-foreground"
                    )}
                  >
                    {count}
                  </span>
                ) : null}
              </Link>
            );
          })}
        </nav>
      </aside>

      {/* Mobile chip bar */}
      <div
        aria-label="Workspace sections"
        className={cn(
          "md:hidden",
          "sticky top-0 z-10 border-b border-border/60 bg-background/80 backdrop-blur"
        )}
      >
        <nav className="flex gap-1.5 overflow-x-auto px-3 py-2">
          {ITEMS.map((item) => {
            const active = isActive(pathname, item);
            const Icon = item.icon;
            const count = item.section
              ? formatCount(counts?.[item.section])
              : null;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs",
                  "border transition-colors",
                  active
                    ? "border-transparent bg-foreground text-background"
                    : "border-border/60 bg-background text-muted-foreground hover:text-foreground"
                )}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{item.label}</span>
                {count !== null && count !== undefined ? (
                  <span className="tabular-nums opacity-70">{count}</span>
                ) : null}
              </Link>
            );
          })}
        </nav>
      </div>
    </>
  );
}
