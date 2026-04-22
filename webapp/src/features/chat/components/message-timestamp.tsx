"use client";

import { useEffect, useReducer } from "react";
import { cn } from "@/lib/utils";
import { formatRelative } from "../lib/message-utils";

interface MessageTimestampProps {
  timestamp: string | null | undefined;
  className?: string;
}

export function MessageTimestamp({
  timestamp,
  className,
}: MessageTimestampProps) {
  // Tick every minute to keep the relative label fresh.
  const [, tick] = useReducer((n: number) => n + 1, 0);

  useEffect(() => {
    if (!timestamp) return;
    const interval = setInterval(tick, 60_000);
    return () => clearInterval(interval);
  }, [timestamp]);

  if (!timestamp) return null;
  const label = formatRelative(timestamp);
  if (!label) return null;

  return (
    <time
      dateTime={timestamp}
      className={cn("text-xs text-muted-foreground", className)}
    >
      {label}
    </time>
  );
}
