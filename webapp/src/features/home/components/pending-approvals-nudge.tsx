"use client";

import Link from "next/link";
import { FileText, ArrowRight } from "lucide-react";

import { useNotificationsQuery } from "@/features/notifications/queries";
import { cn } from "@/lib/utils";

// Compact amber-tinted strip surfaced when the user has unread `draft_ready`
// notifications. Renders nothing when there are none. Self-contained: only
// reads notifications, doesn't mutate. Click navigates to /workspace/drafts.
export function PendingApprovalsNudge() {
  const { data } = useNotificationsQuery({
    unreadOnly: true,
    refetchInterval: 30_000,
  });

  const draftReady = (data?.items ?? []).filter(
    (n) => n.type === "draft_ready"
  );
  const count = draftReady.length;

  if (count === 0) return null;

  return (
    <Link
      href="/workspace/drafts"
      className={cn(
        "group flex items-center justify-between gap-3 rounded-lg border p-3",
        "border-amber-500/30 bg-amber-500/5",
        "transition-colors hover:bg-amber-500/10",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      )}
    >
      <div className="flex items-center gap-3">
        <div className="rounded-md bg-amber-500/15 p-2 text-amber-700 dark:text-amber-400">
          <FileText className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0">
          <p className="text-sm font-medium">
            {count} {count === 1 ? "draft is" : "drafts are"} ready for review
          </p>
          <p className="text-xs text-muted-foreground">
            Approve or reject pending content from your workspace.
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
