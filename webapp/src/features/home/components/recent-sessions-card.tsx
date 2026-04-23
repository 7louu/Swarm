"use client";

import Link from "next/link";
import { useSessionsQuery } from "@/features/chat/queries";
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
  if (days < 7) return `${days}d ago`;
  return new Date(iso).toLocaleDateString();
}

export function RecentSessionsCard() {
  const { data: sessions, isLoading } = useSessionsQuery();

  const items = (sessions ?? []).slice(0, 5);

  return (
    <section
      aria-labelledby="recent-sessions-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <div className="flex items-center justify-between">
        <h2
          id="recent-sessions-heading"
          className="text-sm font-semibold tracking-tight"
        >
          Recent conversations
        </h2>
        <Link
          href="/chat"
          className="text-xs font-medium text-primary hover:underline"
        >
          Open chat
        </Link>
      </div>

      <ul className="mt-4 space-y-1">
        {isLoading ? (
          <li className="px-1 py-2 text-sm text-muted-foreground">Loading…</li>
        ) : items.length === 0 ? (
          <li className="px-1 py-2 text-sm text-muted-foreground">
            No conversations yet. Start a chat with any agent above.
          </li>
        ) : (
          items.map((s) => (
            <li key={s.session_id}>
              <Link
                href={`/chat/${s.session_id}`}
                className={cn(
                  "flex items-center justify-between gap-3 rounded-lg px-2 py-2",
                  "transition-colors hover:bg-accent focus-visible:outline-none",
                  "focus-visible:ring-2 focus-visible:ring-ring"
                )}
              >
                <span className="min-w-0 truncate text-sm">
                  {s.title ?? "Untitled conversation"}
                </span>
                <span className="shrink-0 text-xs text-muted-foreground">
                  {formatRelative(s.created_at)}
                </span>
              </Link>
            </li>
          ))
        )}
      </ul>
    </section>
  );
}
