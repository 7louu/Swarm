"use client";

import { MessageSquare, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { formatSessionDate } from "../lib/message-utils";

interface SessionListItemProps {
  sessionId: string;
  createdAt: string;
  title?: string;
  isActive: boolean;
  isCollapsed?: boolean;
  onSelect: () => void;
  onDelete: () => void;
}

export function SessionListItem({
  sessionId,
  createdAt,
  title,
  isActive,
  isCollapsed = false,
  onSelect,
  onDelete,
}: SessionListItemProps) {
  const label = title ?? `Chat ${sessionId.slice(0, 6)}`;

  if (isCollapsed) {
    return (
      <button
        type="button"
        onClick={onSelect}
        title={label}
        aria-label={label}
        className={cn(
          "flex h-9 w-9 items-center justify-center rounded-md transition-colors",
          isActive
            ? "bg-primary/15 text-primary"
            : "text-muted-foreground hover:bg-muted hover:text-foreground",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        )}
      >
        <MessageSquare className="h-4 w-4" aria-hidden="true" />
      </button>
    );
  }

  return (
    <div
      className={cn(
        "group relative flex items-center gap-2 rounded-md transition-colors",
        isActive ? "bg-primary/10" : "hover:bg-muted"
      )}
    >
      <button
        type="button"
        onClick={onSelect}
        className={cn(
          "flex min-w-0 flex-1 flex-col items-start gap-0.5 px-3 py-2 text-left",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-md"
        )}
      >
        <span
          className={cn(
            "w-full truncate text-sm",
            isActive ? "font-medium text-primary" : "text-foreground"
          )}
        >
          {label}
        </span>
        <span className="text-xs text-muted-foreground">
          {formatSessionDate(createdAt)}
        </span>
      </button>
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        onClick={(e) => {
          e.stopPropagation();
          onDelete();
        }}
        aria-label={`Delete ${label}`}
        className="mr-1 opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100"
      >
        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
      </Button>
    </div>
  );
}
