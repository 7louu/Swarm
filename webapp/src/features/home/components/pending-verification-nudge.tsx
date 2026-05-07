"use client";

import Link from "next/link";
import { MailWarning, ArrowRight } from "lucide-react";
import { useQuery } from "@tanstack/react-query";

import { adminUsersApi } from "@/features/admin/api";
import type { AdminUsersListResponse } from "@/features/admin/types";
import { cn } from "@/lib/utils";

// We only need the count, so request page_size=1 and read `total`.
const QS = "page=1&page_size=1&email_verified=false";

// Admin-tier compact strip surfacing how many users have not yet verified
// their email. Hidden when the count is 0 or while the query is in flight
// (we do not want to flash the strip and then hide it).
export function PendingVerificationNudge() {
  const { data, isLoading } = useQuery<AdminUsersListResponse>({
    queryKey: ["admin", "pending-verification"],
    queryFn: () => adminUsersApi.list(QS),
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });

  if (isLoading) return null;
  const count = data?.total ?? 0;
  if (count === 0) return null;

  return (
    <Link
      href="/users?email_verified=false"
      className={cn(
        "group flex items-center justify-between gap-3 rounded-lg border p-3",
        "border-amber-500/30 bg-amber-500/5",
        "transition-colors hover:bg-amber-500/10",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      )}
    >
      <div className="flex items-center gap-3">
        <div className="rounded-md bg-amber-500/15 p-2 text-amber-700 dark:text-amber-400">
          <MailWarning className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0">
          <p className="text-sm font-medium">
            {count} {count === 1 ? "user has" : "users have"} not verified their
            email
          </p>
          <p className="text-xs text-muted-foreground">
            Resend verification or follow up from the admin users page.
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
