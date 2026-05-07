"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";
import { ExternalLink } from "lucide-react";

import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useDetailDrawer } from "@/features/workspace/hooks/use-detail-drawer";
import { TicketDetail } from "@/features/tickets/components/ticket-detail";
import { LeadDetail } from "@/features/leads/components/lead-detail";
import { ProjectDetail } from "@/features/projects/components/project-detail";
import { DraftDetail } from "@/features/drafts/components/draft-detail";
import { EventDetail } from "@/features/events/components/event-detail";

type Section = "tickets" | "leads" | "projects" | "drafts" | "events";

const SECTION_META: Record<Section, { title: string; hrefBase: string }> = {
  tickets: { title: "Ticket", hrefBase: "/workspace/tickets" },
  leads: { title: "Lead", hrefBase: "/workspace/leads" },
  projects: { title: "Project", hrefBase: "/workspace/projects" },
  drafts: { title: "Draft", hrefBase: "/workspace/drafts" },
  events: { title: "Run", hrefBase: "/workspace/automation/runs" },
};

function getSection(pathname: string | null): Section | null {
  if (!pathname) return null;
  // Support both the automation/runs path and legacy /workspace/events path
  if (pathname.match(/^\/workspace\/automation\/runs\/?$/)) return "events";
  const match = pathname.match(/^\/workspace\/(tickets|leads|projects|drafts|events)\/?$/);
  return (match?.[1] as Section) ?? null;
}

function renderBody(section: Section, id: string) {
  switch (section) {
    case "tickets":
      return <TicketDetail id={id} />;
    case "leads":
      return <LeadDetail id={id} />;
    case "projects":
      return <ProjectDetail idOrKey={id} />;
    case "drafts":
      return <DraftDetail id={id} />;
    case "events":
      return <EventDetail id={id} />;
  }
}

export function DetailDrawer() {
  const pathname = usePathname();
  const section = getSection(pathname);
  const { id, close, isOpen } = useDetailDrawer();

  // Only mount / render on eligible list pages.
  if (!section) return null;

  const meta = SECTION_META[section];

  return (
    <Sheet open={isOpen} onOpenChange={(o) => { if (!o) close(); }}>
      <SheetContent
        side="right"
        className="w-full sm:!max-w-2xl"
      >
        <SheetHeader className="flex-row items-center justify-between gap-3 border-b pr-10">
          <div className="flex flex-col gap-0.5">
            <SheetTitle>{meta.title}</SheetTitle>
            <SheetDescription className="text-xs">
              Quick view
            </SheetDescription>
          </div>
          {id ? (
            <Link
              href={`${meta.hrefBase}/${id}`}
              className={cn(
                buttonVariants({ variant: "ghost", size: "sm" }),
                "gap-1.5 text-xs"
              )}
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Open page
            </Link>
          ) : null}
        </SheetHeader>
        <div className="flex-1 overflow-y-auto">
          {id ? renderBody(section, id) : null}
        </div>
      </SheetContent>
    </Sheet>
  );
}
