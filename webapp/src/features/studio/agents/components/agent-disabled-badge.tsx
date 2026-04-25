"use client";

import { CircleSlash } from "lucide-react";

import { cn } from "@/lib/utils";

interface AgentDisabledBadgeProps {
  // Visual size variant. `sm` is used inside compact cards (home grid),
  // `md` is used in the larger persona cards.
  size?: "sm" | "md";
  className?: string;
}

// Pill that signals an agent is currently disabled by a feature flag.
// Uses warm amber tones (not destructive red) because the agent is paused,
// not broken — and because destructive red is reserved for delete actions.
export function AgentDisabledBadge({
  size = "md",
  className,
}: AgentDisabledBadgeProps) {
  return (
    <span
      role="status"
      aria-label="Agent currently unavailable"
      className={cn(
        "inline-flex items-center gap-1 rounded-full border border-amber-300/70 bg-amber-100/90 font-semibold uppercase tracking-wide text-amber-900 shadow-sm dark:border-amber-400/40 dark:bg-amber-500/15 dark:text-amber-200",
        size === "sm" ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-1 text-[11px]",
        className,
      )}
    >
      <CircleSlash
        className={cn(size === "sm" ? "h-3 w-3" : "h-3.5 w-3.5")}
        aria-hidden="true"
      />
      Unavailable
    </span>
  );
}
