"use client";

import { useEffect, useReducer } from "react";
import { cn } from "@/lib/utils";
import { formatRelative } from "../lib/message-utils";

interface MessageTimestampProps {
  timestamp: string | null | undefined;
  showOnHover?: boolean;
  className?: string;
}

export function MessageTimestamp({
  timestamp,
  showOnHover = false,
  className,
}: MessageTimestampProps) {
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
      className={cn(
        "text-xs text-muted-foreground transition-opacity duration-200",
        showOnHover && "opacity-0 group-hover:opacity-100",
        className
      )}
    >
      {label}
    </time>
  );
}
