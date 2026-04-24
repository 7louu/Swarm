"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const TABS = [
  { href: "/workspace/tickets", label: "Tickets" },
  { href: "/workspace/leads", label: "Leads" },
  { href: "/workspace/projects", label: "Projects" },
  { href: "/workspace/drafts", label: "Drafts" },
  { href: "/workspace/events", label: "Events" },
] as const;

export function WorkspaceNav() {
  const pathname = usePathname();
  return (
    <nav className="border-b bg-background">
      <div className="flex items-center gap-1 px-6">
        {TABS.map((tab) => {
          const active = pathname?.startsWith(tab.href);
          return (
            <Link
              key={tab.href}
              href={tab.href}
              className={cn(
                "relative px-4 py-3 text-sm font-medium transition-colors",
                active
                  ? "text-foreground"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              {tab.label}
              {active ? (
                <span className="absolute inset-x-2 -bottom-px h-0.5 bg-foreground" />
              ) : null}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
