"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { adminUsersApi } from "@/features/admin/api";
import type { AdminUsersListResponse } from "@/features/admin/types";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

function formatRelative(iso: string) {
  const then = new Date(iso).getTime();
  const diff = Date.now() - then;
  const mins = Math.floor(diff / 60_000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 30) return `${days}d ago`;
  return new Date(iso).toLocaleDateString();
}

const QS = "page=1&page_size=3&sort=created_at&order=desc";

// Admin-tier card showing the three most recent signups. Read-only, links
// each row to the admin users page row (filtered by id query). Reuses the
// existing /api/admin/users endpoint — no new backend.
export function RecentSignupsCard() {
  const { data, isLoading } = useQuery<AdminUsersListResponse>({
    queryKey: ["admin", "recent-signups"],
    queryFn: () => adminUsersApi.list(QS),
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });

  const items = data?.items ?? [];

  return (
    <section
      aria-labelledby="recent-signups-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <div className="flex items-center justify-between">
        <h2
          id="recent-signups-heading"
          className="text-sm font-semibold tracking-tight"
        >
          Recent signups
        </h2>
        <Link
          href="/users"
          className="text-xs font-medium text-primary hover:underline"
        >
          View all
        </Link>
      </div>

      <ul className="mt-4 space-y-1">
        {isLoading ? (
          <>
            <li className="px-1 py-2">
              <Skeleton className="h-4 w-3/4" />
            </li>
            <li className="px-1 py-2">
              <Skeleton className="h-4 w-2/3" />
            </li>
            <li className="px-1 py-2">
              <Skeleton className="h-4 w-1/2" />
            </li>
          </>
        ) : items.length === 0 ? (
          <li className="px-1 py-2 text-sm text-muted-foreground">
            No recent signups.
          </li>
        ) : (
          items.map((u) => (
            <li key={u.id}>
              <Link
                href={`/users?q=${encodeURIComponent(u.email)}`}
                className={cn(
                  "flex items-center justify-between gap-3 rounded-lg px-2 py-2",
                  "transition-colors hover:bg-accent focus-visible:outline-none",
                  "focus-visible:ring-2 focus-visible:ring-ring"
                )}
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">
                    {u.display_name ?? u.email}
                  </p>
                  {u.display_name ? (
                    <p className="truncate text-xs text-muted-foreground">
                      {u.email}
                    </p>
                  ) : null}
                </div>
                <span className="shrink-0 text-xs text-muted-foreground">
                  {formatRelative(u.created_at)}
                </span>
              </Link>
            </li>
          ))
        )}
      </ul>
    </section>
  );
}
