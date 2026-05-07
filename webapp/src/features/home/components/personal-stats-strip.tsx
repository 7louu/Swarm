"use client";

import { useState } from "react";
import { MessageCircle, Sparkles } from "lucide-react";

import { useSessionsQuery } from "@/features/chat/queries";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

// Thin, full-width strip showing how many conversations the user has had in
// the last 7 days. Personal touch — gives the home page a "this is yours"
// feel without spending another full card row. Hidden until the sessions
// query resolves, so we don't flash a zero state.
export function PersonalStatsStrip() {
  const { data: sessions, isLoading } = useSessionsQuery();
  const [now] = useState<number>(() => Date.now());

  if (isLoading || !sessions) return null;

  const recent = sessions.filter((s) => {
    const t = new Date(s.created_at).getTime();
    return Number.isFinite(t) && now - t <= WEEK_MS;
  }).length;
  const total = sessions.length;

  // Choose the more interesting framing depending on activity level.
  const primary =
    recent > 0
      ? `${recent} conversation${recent === 1 ? "" : "s"} this week`
      : total > 0
      ? `${total} conversation${total === 1 ? "" : "s"} so far`
      : "Your conversations will appear here";

  return (
    <div className="flex items-center justify-between gap-3 rounded-lg border border-border/60 bg-card/60 px-4 py-2.5">
      <div className="flex items-center gap-2 text-sm">
        <MessageCircle
          aria-hidden="true"
          className="h-4 w-4 text-muted-foreground"
        />
        <span className="font-medium">{primary}</span>
      </div>
      {recent > 0 ? (
        <div className="flex items-center gap-1 text-xs text-muted-foreground">
          <Sparkles aria-hidden="true" className="h-3 w-3 text-primary" />
          <span>Keep the streak going</span>
        </div>
      ) : null}
    </div>
  );
}
